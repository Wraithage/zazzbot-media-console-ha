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
  - `zmc.play_channel`: play any channel from ZMC's full channel catalog (not just your favorites) from a button, script, or automation

## Playing Non-Favorite Channels (`zmc.play_channel`)

The **Channel** dropdown only lists the favorites configured in ZMC so the list stays manageable. Use the `zmc.play_channel` action when you want a button, script, or automation to tune any other channel in ZMC's catalog.

Parameters (inside `data:`):

- `channel` (required): Which channel to play. Accepts a favorite label, channel ID, channel number, or channel name (for example, `"40"`, `"Liquid Metal"`, or `"liquidmetal"`).
- `target` (optional): Which **Google Cast speaker or group** to play on. This is a ZMC Cast device name, not a Home Assistant entity ID. If omitted, it uses whatever is currently chosen in the **Target** dropdown. Trailing spaces in Cast group names are preserved as-is, so match the exact name shown in the dropdown.
- `entity_id` (optional): Which **ZMC integration instance** to send the command to (for example, `media_player.office_zazzbot_media_console`). Only needed if you have more than one ZMC server configured in Home Assistant.

```yaml
action: zmc.play_channel
data:
  channel: "40"
  target: "Office"
  entity_id: media_player.office_zazzbot_media_console # optional if you only have one ZMC server
```

## Installation (HACS / Marketplace Custom Repository)

1. Open HACS (or Marketplace) in Home Assistant.
2. Go to **Integrations** -> menu (`...`) -> **Custom repositories**.
3. Add `https://github.com/Wraithage/zazzbot-media-console-ha` as an **Integration**.
4. Install **ZazzBot Media Console** and restart Home Assistant.
5. Add it under **Settings -> Devices & Services -> Add Integration -> ZazzBot Media Console**.
