# HA_CoolLedX

A Home Assistant custom integration for CoolLED, CoolLEDX, iLed and iPixel Color Bluetooth matrix LED signs: scrolling text, static messages, graphics, animations and ready-made presets.

[![Release](https://img.shields.io/github/v/release/omc69/HA_CoolLedX?style=flat)](https://github.com/omc69/HA_CoolLedX/releases)
[![Home Assistant minimum](https://img.shields.io/badge/HA-%E2%89%A5%202025.1.0-41BDF5?style=flat)](hacs.json)
[![Tests](https://img.shields.io/github/actions/workflow/status/omc69/HA_CoolLedX/tests.yml?branch=master&style=flat&label=Tests)](https://github.com/omc69/HA_CoolLedX/actions/workflows/tests.yml)
[![License](https://img.shields.io/github/license/omc69/HA_CoolLedX?style=flat)](LICENSE)

![CoolLedX](custom_components/coolledx/brand/logo.png)

## Origin

HA_CoolLedX is based on [eigger/hass-ble-led-sign](https://github.com/eigger/hass-ble-led-sign) (MIT) and includes the 16-row matrix work from [desafarik/hass-ble-led-sign](https://github.com/desafarik/hass-ble-led-sign). It uses its own domain, `coolledx`, so it can be installed next to the upstream integration.

What it adds on top of upstream 3.0.0:

- **16-row CoolLED/CoolLEDX panels** (16×32, 16×64, 16×96) with the 8+8 bit layout, RGB text and NotoSans (Latin and Cyrillic), from the desafarik branch.
- **Correct brightness on 16-row panels.** The +10 offset is only what the CoolLED app sends to 12-row 1248 panels; on 16-row panels it made HA brightness 246–255 wrap to nearly dark. Values are now clamped on every panel.
- **Correct colors in animations on color panels.** The sign reads animation data grouped by plane (all red planes, then all green, then all blue), the layout of the CoolLED app's own animations.
- **Unanswered transfer packets are sent again** (up to 3 times, like the app) instead of failing the whole transfer.
- **`send_text` animation options** (`animation`, `speed`, `rainbow`, `bg_color`) reach the sign again.
- **New `coolledx.send_preset` action** with blink and scroll presets.
- **New `coolledx.send_motif` action** with 360 bundled motifs for 16x96 color panels: 62 still images, 147 animations and 151 emojis ([catalog](docs/motifs.md)).

## Supported devices

| Device family | Driver | Bluetooth match | Highlights |
|---------------|--------|-----------------|------------|
| **CoolLED / CoolLEDX / iLed** | `coolled` | `CoolLED*`, `iLed*`, UUID `0xFFF0` | Full matrix control, 12- and 16-row panels, 7-color / full RGB, animations, speed and brightness |
| **iPixel Color** | `ipixel_color` | `LED_BLE*`, UUID `0x00FA`, `0xAE00` | Real-time text, images, animations, clock/scoreboard control frames |

Tested by the maintainer on a CoolLEDX 16×96 (7 colors) through an ESPHome Bluetooth proxy.

## Requirements

- **Home Assistant:** 2025.1.0 or later.
- **Bluetooth:** a local Bluetooth adapter or an ESPHome Bluetooth proxy with `active: true`.
- **Device:** a sign from [Supported devices](#supported-devices).

## Installation

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=omc69&repository=HA_CoolLedX&category=integration)

1. Click the badge, or add <https://github.com/omc69/HA_CoolLedX> as a custom repository (type *Integration*) in HACS / Marketplace.
2. Select **Install** and restart Home Assistant.
3. Continue with [Configuration](#configuration).

Close the vendor app (CoolLED1248, iPixel Color) first: the sign accepts one connection at a time.

## Configuration

1. Under **Settings → Devices & services**, choose **Add integration → CoolLedX**, or accept the discovered sign.
2. Check that the detected size matches your panel (for example `16x96`). Right after a Home Assistant restart the advertisement may not carry the size yet and a 12×48 default appears; wait a minute or add the sign manually.

Use **Configure** to change the device password (default `000000`), retry count and packet delay. With an ESPHome proxy a packet delay of **50 ms** has proven reliable for animations; 15 ms dropped packets.

## Quick start

Text and an icon with `coolledx.write` (rendered at the sign's resolution; the sign keeps its current display mode):

```yaml
action: coolledx.write
target:
  entity_id: light.coolledx_display_power
data:
  payload:
    - type: text
      value: "Hello HA"
      x: 2
      y: 3
      size: 10
      color: cyan
```

### Presets

```yaml
action: coolledx.send_preset
target:
  entity_id: light.coolledx_display_power
data:
  preset: scroll_alarm   # blink_red, blink_green, blink_blue, blink_yellow,
                         # blink_magenta, blink_cyan, blink_white,
                         # scroll_alarm, scroll_sos
  mode: down             # scroll presets only: static, left (default), right,
                         # up, down, snowflake, picture, laser
  color: red             # scroll presets only
  speed_ms: 500          # blink presets only
```

Display modes as seen on a CoolLEDX 16×96: `snowflake` builds the text from falling pixels, `picture` from two bars moving out from the middle, `laser` from left to right.

### Motifs

```yaml
action: coolledx.send_motif
target:
  entity_id: light.coolledx_display_power
data:
  motif: d120      # see docs/motifs.md: s = still, d = animation, e = emoji
  speed_ms: 200    # optional, time per frame
  dry_run: false   # true only updates the render preview
```

Or pick one in the **Motif** select entity (`select.coolledx_<id>_motif`); choosing an entry sends it right away, so it works directly on a dashboard.

Motifs are made for 16x96 CoolLED color panels and are refused on other sizes. Each one is sent byte for byte; animations take about 2.7 s per frame to transfer at 50 ms packet delay.

Source: the motif data comes from the assets of the CoolLED1248 Android app (version 2.7.12) and is converted by `scripts/build_motifs.py`. The maintainer considers it free to use. Logos and names of companies and products shown in some motifs are trademarks of their owners.

### Animations and JT files

- `coolledx.send_animation` sends a GIF/APNG (up to 60 frames). Transfer time grows with the frame count: about 2.7 s per frame on a 16×96 color panel at 50 ms packet delay.
- `coolledx.send_jt` sends a CoolLED JT program file (`aniData` or `graffitiData`) byte for byte.

## AI agents / MCP

The integration offers an LLM API called **CoolLedX** to Assist and to the Home Assistant [MCP Server](https://www.home-assistant.io/integrations/mcp_server/) (from upstream 3.0.0). Tools: `list_signs`, `get_payload_guide`, `show_on_sign`. Administrators only; agent payloads are rendered in a sandbox and cannot configure the sign. Details in the [user guide](docs/user-guide.md).

## Important limitations

- **One connection at a time.** Close vendor apps before connecting from Home Assistant.
- **Packet loss.** Large images and animations need a stable link; raise **Packet Delay** or **Retry Count** if transfers fail.

## Documentation

- [User guide](docs/user-guide.md): device profiles, color capabilities, entities, actions, animations and `imagespec` layouts.
- [Troubleshooting](docs/troubleshooting.md): connection debugging, proxy setup and diagnostic entities.
- [Development and testing](docs/development.md).
- [Payload examples](docs/payload.md).

## Support

[Issues](https://github.com/omc69/HA_CoolLedX/issues) for bugs and feature requests.

## License

Released under the [MIT License](LICENSE). Copyright (c) 2025 eigger for the upstream code; changes in this repository are released under the same license.
