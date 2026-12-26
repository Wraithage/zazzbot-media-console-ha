# ZazzBot Media Console — Home Assistant Integration

Custom Home Assistant integration for [ZazzBot Media Console (ZMC)](https://github.com/Wraithage/zazzbot-media-console).

## Features (v0.2.0)

- UI-based setup (`config_flow`) with base URL and fallback polling interval
- Persistent WebSocket (`/ws`) client with automatic reconnect backoff:
  - Instant `metadata`, `devices`, and `volumes` push updates
  - `set_volume` control over WebSocket (`VOLUME_SET`)
  - Fires a Home Assistant `zmc_discord_alert` event on `discord_alert` messages
  - Automatic REST polling fallback if the WebSocket disconnects
- Automatic discovery via ZMC's existing REST endpoints:
  - `/current_metadata` (playback state, track info, artwork)
  - `/devices` (Google Cast targets, exact friendly names preserved)
  - `/api/favorites` (quick source list)
  - `/api/channels` (channel ID lookup)
- Native entities:
  - `media_player`: state, now-playing metadata, artwork, source selection (favorites), volume set, stop / turn off, plus `ws_connected` and per-speaker `volumes` attributes
  - `select`: active Google Cast target selector

## Planned / Optional Next Steps

- Optional config toggle to expose all `/api/channels` entries or a custom `zmc.play_channel` service
- GitHub release tag for HACS custom repository installation

## Installation (HACS Custom Repository)

1. Open HACS in Home Assistant.
2. Go to **Integrations** -> menu (`...`) -> **Custom repositories**.
3. Add `https://github.com/Wraithage/zazzbot-media-console-ha` as an **Integration**.
4. Install **ZazzBot Media Console** and restart Home Assistant.
5. Add it under **Settings -> Devices & Services -> Add Integration -> ZazzBot Media Console**.
