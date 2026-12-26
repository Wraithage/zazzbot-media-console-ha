# ZazzBot Media Console — Home Assistant Integration

Custom Home Assistant integration for [ZazzBot Media Console (ZMC)](https://github.com/Wraithage/zazzbot-media-console).

## Features (v0.2.2)

- UI-based setup (`config_flow`) with base URL and fallback polling interval
- Persistent WebSocket (`/ws`) client with automatic reconnect backoff:
  - Instant `metadata`, `devices`, and `volumes` push updates
  - `set_volume` control over WebSocket (`VOLUME_SET`)
  - Fires a Home Assistant `zmc_discord_alert` event on `discord_alert` messages
  - Automatic REST polling fallback if the WebSocket disconnects
- Automatic discovery via ZMC's existing REST endpoints:
  - `/current_metadata` (playback state, track info, artwork)
  - `/devices` (Google Cast targets, exact friendly names preserved)
  - `/api/favorites` (quick source and channel list)
  - `/api/channels` (full catalog lookup for `zmc.play_channel`)
- Native entities:
  - `media_player`: state, now-playing metadata, artwork, source selection (favorites), play / turn_on / stop / turn_off / toggle, volume set, plus `ws_connected`, `busy`, `selected_target`, `selected_channel`, and per-speaker `volumes` attributes
  - `select` (Target): active Google Cast target selector
  - `select` (Channel): favorite channel selector used by `turn_on` / `media_play` / `toggle`
- Service:
  - `zmc.play_channel`: start streaming any favorite or `/api/channels` entry by label, ID, number, or name (with optional `target` and `entity_id`)

## Service Example

```yaml
action: zmc.play_channel
data:
  channel: "40" # or "Liquid Metal", "liquidmetal", or any /api/channels entry
  target: "Office" # optional; defaults to the currently selected target
```

## Installation (HACS / Marketplace Custom Repository)

1. Open HACS (or Marketplace) in Home Assistant.
2. Go to **Integrations** -> menu (`...`) -> **Custom repositories**.
3. Add `https://github.com/Wraithage/zazzbot-media-console-ha` as an **Integration**.
4. Install **ZazzBot Media Console** and restart Home Assistant.
5. Add it under **Settings -> Devices & Services -> Add Integration -> ZazzBot Media Console**.
