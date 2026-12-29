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
| `factory-backup/` | sha256 of a full factory flash (16 MB; the image itself isn't in git). Restore: `esptool --port /dev/ttyACM0 write-flash 0 factory-16MB.bin` |
| `cad/` | FreeCAD scripts for the desk stand (below) |

## Use

```sh
pio run -t upload                      # flash; tools/enter_bootloader.py reboots the board into download mode first
sudo cp host/70-cyd-media-remote.rules /etc/udev/rules.d/ && sudo udevadm control --reload && sudo udevadm trigger
host/install.sh                        # systemd user services: cyd-eq-filter + cyd-eq
```

On the screen: tap **BASS** / **TREBLE** (the label) to reset that slider to 0. EQ values are saved on the board.

**Screensaver:** after 2 minutes with no touch, the screen dims and the time bounces around the edges, changing
colour at each bounce. Any touch wakes it; that touch sends no key. The board has no clock: `cyd-eq` sends it the
local time on connect and every minute. Without `cyd-eq` the saver shows `--:--`.

## Serial commands (115200, newline-terminated)

| Command | Effect |
|---|---|
| `?` | Reply `EQ bass=<dB> treble=<dB>` and the touch chip ID (`TP chip=0x64 ...`) |
| `CAL` | 5-point touch calibration: crosshairs on screen, logs `CAL target=… raw=…`; sends no keys |
| `BOOTLOADER` | Reboot into ROM download mode (used by the pre-upload hook) |
| `TIME <n>` | Set the clock: `n` = local wall-clock seconds since 1970-01-01 00:00 (sent by `cyd-eq`) |
| `SAVER` | Start the screensaver now; logs `SAVER on` / `SAVER off` |

The board also logs `TOUCH raw=… at=…` and `KEY 0x00E2` lines, one per tap/key.

## Tests

```sh
g++ -std=c++17 -Wall -Isrc test/test_saver.cpp -o /tmp/test_saver && /tmp/test_saver   # screensaver logic
python3 -m unittest discover -s host/tests                                              # host bridge
```

After changing `host/cyd-eq.py`, run `host/install.sh` and `systemctl --user restart cyd-eq`: the service runs the
installed copy, and `install.sh` does not restart a running service.

## Flashing by hand

If upload can't find the board: unplug, hold **BOOT**, plug in, release BOOT, `pio run -t upload`, then tap **RST**.
In download mode the screen keeps its last image, so a frozen UI doesn't mean it failed.

## Stand

A 3D-printed desk stand that holds the board at a 15° lean, with four M3 × 12 button-head screws and M3 nuts in
pockets on the back. It prints standing on its base with no supports.

**See it in 3D:** [the stand](https://fc-gallery.sirddail.net/#/m/cyd-stand/2) and
[the stand with the board, screws and nuts](https://fc-gallery.sirddail.net/#/m/cyd-stand-assembly/2), in
[fc-gallery](https://fc-gallery.sirddail.net), a read-only [fc-viewer](https://github.com/dvystrcil/fc-viewer).
Download STL works from the viewer.

`cad/stand_fc.py` builds it and checks it: the fit of the screws, nuts and board, overhangs, and a clean mesh. It writes
`stand.stl`, `stand.step` and `stand.FCStd` to `~/Documents/cyd-media-remote` (`STAND_OUT`), and exits non-zero if a
check fails. It uses [Print Preflight](https://github.com/dvystrcil/fc-print-preflight) 0.8.0 or newer (`PRINT_PREFLIGHT`), and the
cast look and the print profile from [vt350](https://github.com/dvystrcil/vt350) (`VT350_REPO`). With LCDwiki's
board model ([ES3C28P_3D.zip](https://www.lcdwiki.com/res/ES3C28P/ES3C28P_3D.zip), unzipped to
`$STAND_OUT/vendor/`) it also builds the assembly. Run `cad/cyd_colours_fc.py` once first if you want it coloured.

```sh
xvfb-run -a $FREECAD $PWD/cad/stand_fc.py        # $FREECAD: your FreeCAD 1.x AppImage or binary
```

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

## Licence

- **Firmware and host tools:** MIT ([LICENSE](LICENSE)).
- **The models (`cad/`):** CC BY-NC 4.0, as on Printables ([cad/LICENSE](cad/LICENSE)). This covers the scripts that build them and every STL, STEP and FCStd they write. The FreeCAD files carry it in their own `License` field, which fc-viewer and fc-gallery show.
- **LCDwiki's ES3C28P board model** isn't in the repo. The assemblies include it under LCDwiki's own terms, which are labelled in the file.
- **Older releases:** versions published before 2026-12-05 were MIT and stay MIT.
- **Per-file declarations:** [REUSE.toml](REUSE.toml) (https://reuse.software).
