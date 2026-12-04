# CYD Media Remote

A touch media controller on a **Freenove FNK0104B** (2.8" ESP32-S3, ILI9341 + FT6336U capacitive touch):
previous / play-pause / next, volume ± (hold to repeat), mute, and **bass / treble** sliders.

```mermaid
flowchart LR
  T[Touch screen] --> E[ESP32-S3]
  E -- "USB HID media keys" --> OS[Linux desktop]
  E -- "USB serial: EQ bass=3 treble=-2" --> H[host/cyd-eq.py]
  H -- "pw-cli set-param" --> EQ[PipeWire filter-chain<br/>low-shelf 120 Hz + high-shelf 6 kHz]
  H -- "filters metadata: follow default output" --> EQ
  EQ --> OUT[Default output: BT / speakers]
```

| Part | What it is |
|---|---|
| `src/` | Firmware (PlatformIO, Arduino, LovyanGFX). USB = TinyUSB HID consumer control + CDC serial |
| `host/cyd-eq.conf` | PipeWire filter-chain: two-band EQ, a WirePlumber smart filter |
| `host/cyd-eq.py` | Serial → EQ gains bridge; keeps the EQ in front of the current default output |
| `host/70-cyd-media-remote.rules` | udev: desktop user can open the board's serial port; `/dev/cyd-media-remote` |
| `factory-backup/` | Full factory flash (16 MB) + sha256. Restore: `esptool --port /dev/ttyACM0 write-flash 0 factory-16MB.bin` |

## Use

```sh
pio run -t upload                      # flash; tools/enter_bootloader.py reboots the board into download mode first
sudo cp host/70-cyd-media-remote.rules /etc/udev/rules.d/ && sudo udevadm control --reload && sudo udevadm trigger
host/install.sh                        # systemd user services: cyd-eq-filter + cyd-eq
```

On the screen: tap **BASS** / **TREBLE** (the label) to reset that slider to 0. EQ values are saved on the board.

## Serial commands (115200, newline-terminated)

| Command | Effect |
|---|---|
| `?` | Reply `EQ bass=<dB> treble=<dB>` and the touch chip ID (`TP chip=0x64 ...`) |
| `CAL` | 5-point touch calibration: crosshairs on screen, logs `CAL target=… raw=…`; sends no keys |
| `BOOTLOADER` | Reboot into ROM download mode (used by the pre-upload hook) |

The board also logs `TOUCH raw=… at=…` and `KEY 0x00E2` lines, one per tap/key.

## Flashing by hand

If upload can't find the board: unplug, hold **BOOT**, plug in, release BOOT, `pio run -t upload`, then tap **RST**.
In download mode the screen keeps its last image, so a frozen UI doesn't mean it failed.

## Notes

- Touch is read straight from the FT6336U (`src/touch.h`), not through LovyanGFX. The raw→screen mapping in
  `src/main.cpp` is a least-squares fit from a `CAL` run on this board; both axes are mirrored compared to the obvious guess.

- Media keys need no PC software. Bass/treble only work with `cyd-eq` running, by design: desktops ignore the HID bass/treble usages.
- Bluetooth outputs are themselves a WirePlumber smart filter (a loopback) in front of the real device. The bridge
  targets the EQ at the device and marks the Bluetooth loopback `filter.smart.after = ["cyd-eq"]`, giving
  stream → EQ → BT loopback → device. With the EQ after the loopback, WirePlumber relinked the loopback's own stream
  on every play/pause, and the headset mute flipped or refused to clear.
- Boosting (+dB) can clip loud material; there's no automatic pre-gain.
- Pins come from Freenove's `Freenove_ESP32_S3_Display` repo (`TFT_eSPI_Setups/FNK0104AB_2.8_240x320_ILI9341.h`, `Sketch_11.1_Touch`).
