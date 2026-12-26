"""Async HTTP and WebSocket client for the ZazzBot Media Console API."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import json
import logging
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import aiohttp

from .const import (
    WS_HEARTBEAT_SECONDS,
    WS_RECONNECT_MAX_SECONDS,
    WS_RECONNECT_MIN_SECONDS,
)

_LOGGER = logging.getLogger(__name__)


class ZmcApiError(Exception):
    """Base exception for ZMC API errors."""


class ZmcConnectionError(ZmcApiError):
    """Raised when ZMC cannot be reached."""


class ZmcApiClient:
    """Thin aiohttp client wrapping ZMC's REST endpoints."""

    def __init__(self, base_url: str, session: aiohttp.ClientSession) -> None:
        self.base_url = base_url.rstrip("/")
        self._session = session

    def resolve_url(self, path_or_url: str | None) -> str | None:
        """Resolve a relative ZMC URL against base_url."""
        if not path_or_url:
            return None
        if path_or_url.startswith(("http://", "https://")):
            return path_or_url
        return f"{self.base_url}/{path_or_url.lstrip('/')}"

    @property
    def ws_url(self) -> str:
        """Derive the WebSocket /ws endpoint URL from base_url."""
        parts = urlsplit(self.base_url)
        scheme = "wss" if parts.scheme == "https" else "ws"
        path = f"{parts.path.rstrip('/')}/ws"
        return urlunsplit((scheme, parts.netloc, path, "", ""))

    async def _get_json(self, path: str, timeout: int = 10) -> Any:
        url = f"{self.base_url}{path}"
        try:
            async with self._session.get(
                url, timeout=aiohttp.ClientTimeout(total=timeout)
            ) as resp:
                resp.raise_for_status()
                return await resp.json()
        except aiohttp.ClientError as err:
            raise ZmcConnectionError(f"Error connecting to {url}: {err}") from err
        except TimeoutError as err:
            raise ZmcConnectionError(f"Timeout connecting to {url}") from err

    async def _post_json(
        self, path: str, payload: dict[str, Any], timeout: int = 15
    ) -> Any:
        url = f"{self.base_url}{path}"
        try:
            async with self._session.post(
                url,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as resp:
                resp.raise_for_status()
                return await resp.json()
        except aiohttp.ClientError as err:
            raise ZmcConnectionError(f"Error posting to {url}: {err}") from err
        except TimeoutError as err:
            raise ZmcConnectionError(f"Timeout posting to {url}") from err

    async def async_get_metadata(self) -> dict[str, Any]:
        """Fetch current now-playing metadata and playback state."""
        data = await self._get_json("/current_metadata")
        if not isinstance(data, dict):
            raise ZmcApiError("Unexpected /current_metadata payload")
        return data

    async def async_get_devices(self) -> list[str]:
        """Fetch available Google Cast target names (exact strings preserved)."""
        data = await self._get_json("/devices")
        if not isinstance(data, list):
            raise ZmcApiError("Unexpected /devices payload")
        return [str(d) for d in data]

    async def async_get_favorites(self) -> list[dict[str, Any]]:
        """Fetch configured favorite channels."""
        data = await self._get_json("/api/favorites")
        if not isinstance(data, list):
            raise ZmcApiError("Unexpected /api/favorites payload")
        return data

    async def async_get_channels(self) -> list[dict[str, Any]]:
        """Fetch full SiriusXM channel list."""
        data = await self._get_json("/api/channels")
        if not isinstance(data, list):
            raise ZmcApiError("Unexpected /api/channels payload")
        return data

    async def async_play(self, target: str, channel: str) -> dict[str, Any]:
        """Start streaming a channel to a Cast target."""
        return await self._post_json("/play", {"target": target, "channel": channel})

    async def async_stop(self, target: str) -> dict[str, Any]:
        """Stop streaming on a Cast target."""
        return await self._post_json("/stop", {"target": target})

    def create_ws_client(
        self,
        on_message: Callable[[dict[str, Any]], None],
        on_state_change: Callable[[bool], None] | None = None,
    ) -> ZmcWsClient:
        """Create a WebSocket client sharing this client's aiohttp session."""
        return ZmcWsClient(
            self.ws_url,
            self._session,
            on_message=on_message,
            on_state_change=on_state_change,
        )


class ZmcWsClient:
    """Persistent aiohttp WebSocket client for ZMC's /ws endpoint."""

    def __init__(
        self,
        ws_url: str,
        session: aiohttp.ClientSession,
        on_message: Callable[[dict[str, Any]], None],
        on_state_change: Callable[[bool], None] | None = None,
    ) -> None:
        self._ws_url = ws_url
        self._session = session
        self._on_message = on_message
        self._on_state_change = on_state_change
        self._ws: aiohttp.ClientWebSocketResponse | None = None
        self._task: asyncio.Task[None] | None = None
        self._stopping = False
        self._connected = False

    @property
    def connected(self) -> bool:
        """Return True when the WebSocket connection is open."""
        return self._connected and self._ws is not None and not self._ws.closed

    def _set_connected(self, state: bool) -> None:
        if self._connected != state:
            self._connected = state
            if self._on_state_change is not None:
                self._on_state_change(state)

    def start(self) -> None:
        """Start the background reconnect/listen loop."""
        if self._task is not None and not self._task.done():
            return
        self._stopping = False
        self._task = asyncio.create_task(self._run(), name="zmc_ws_client")

    async def stop(self) -> None:
        """Stop the background loop and close the active WebSocket."""
        self._stopping = True
        if self._ws is not None and not self._ws.closed:
            await self._ws.close()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        self._ws = None
        self._set_connected(False)

    async def async_set_volume(self, target: str, level: float) -> None:
        """Send a set_volume command over the active WebSocket."""
        if not self.connected or self._ws is None:
            raise ZmcConnectionError("ZMC WebSocket is not connected.")
        clamped = max(0.0, min(1.0, float(level)))
        payload = {"type": "set_volume", "target": target, "level": clamped}
        try:
            await self._ws.send_json(payload)
        except aiohttp.ClientError as err:
            raise ZmcConnectionError(f"Failed to send WS set_volume: {err}") from err

    async def _run(self) -> None:
        """Maintain the WebSocket connection with exponential backoff."""
        delay = WS_RECONNECT_MIN_SECONDS
        while not self._stopping:
            try:
                async with self._session.ws_connect(
                    self._ws_url,
                    heartbeat=WS_HEARTBEAT_SECONDS,
                    timeout=aiohttp.ClientWSTimeout(ws_close=5.0),
                ) as ws:
                    self._ws = ws
                    self._set_connected(True)
                    delay = WS_RECONNECT_MIN_SECONDS
                    _LOGGER.debug("Connected to ZMC WebSocket at %s", self._ws_url)

                    async for msg in ws:
                        if msg.type == aiohttp.WSMsgType.TEXT:
                            try:
                                payload = json.loads(msg.data)
                            except json.JSONDecodeError:
                                _LOGGER.debug("Ignoring non-JSON WS message: %s", msg.data)
                                continue
                            if isinstance(payload, dict):
                                self._on_message(payload)
                        elif msg.type in (
                            aiohttp.WSMsgType.CLOSED,
                            aiohttp.WSMsgType.CLOSING,
                            aiohttp.WSMsgType.ERROR,
                        ):
                            break
            except asyncio.CancelledError:
                raise
            except (aiohttp.ClientError, TimeoutError, OSError) as err:
                _LOGGER.debug(
                    "ZMC WebSocket disconnected (%s); retrying in %ss", err, delay
                )
            finally:
                self._ws = None
                self._set_connected(False)

            if not self._stopping:
                await asyncio.sleep(delay)
                delay = min(delay * 2, WS_RECONNECT_MAX_SECONDS)
