"""Constants for the ZazzBot Media Console integration."""

from __future__ import annotations

DOMAIN = "zmc"

CONF_BASE_URL = "base_url"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_PORT = 8080
DEFAULT_SCAN_INTERVAL = 3

PLATFORMS = ["media_player", "select"]

# Less-volatile discovery endpoints refreshed less frequently than metadata.
DISCOVERY_REFRESH_SECONDS = 300

# WebSocket reconnect backoff bounds.
WS_RECONNECT_MIN_SECONDS = 2
WS_RECONNECT_MAX_SECONDS = 30
WS_HEARTBEAT_SECONDS = 30

EVENT_DISCORD_ALERT = f"{DOMAIN}_discord_alert"

SERVICE_PLAY_CHANNEL = "play_channel"
ATTR_CHANNEL = "channel"
ATTR_TARGET = "target"
