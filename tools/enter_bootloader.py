# PlatformIO pre-upload hook: if the CYD Media Remote firmware is running, ask it to reboot into
# the ROM download mode (serial command "BOOTLOADER") and point the upload at the port it comes
# back on. With TinyUSB the usual DTR/RTS auto-reset does not work, so without this every flash
# needs BOOT + RST by hand.
import glob
import os
import termios
import time

Import("env")  # noqa: F821  (provided by PlatformIO)

LINK = "/dev/cyd-media-remote"


def _espressif_ports():
    ports = []
    for tty in glob.glob("/sys/class/tty/ttyACM*"):
        dev = os.path.realpath(os.path.join(tty, "device"))
        for d in (dev, os.path.dirname(dev)):
            try:
                with open(os.path.join(d, "idVendor")) as f:
                    if f.read().strip() == "303a":
                        ports.append("/dev/" + os.path.basename(tty))
                        break
            except OSError:
                pass
    return ports


def before_upload(source, target, env):
    if not os.path.exists(LINK):
        print("enter_bootloader: firmware not running; assuming the board is already in download mode")
        return
    fd = os.open(LINK, os.O_RDWR | os.O_NOCTTY)
    attrs = termios.tcgetattr(fd)
    attrs[3] = 0
    termios.tcsetattr(fd, termios.TCSANOW, attrs)
    os.write(fd, b"BOOTLOADER\n")
    time.sleep(0.3)
    os.close(fd)
    print("enter_bootloader: sent BOOTLOADER, waiting for download-mode port")
    deadline = time.time() + 10
    while time.time() < deadline:
        time.sleep(0.5)
        if not os.path.exists(LINK) and _espressif_ports():
            port = _espressif_ports()[0]
            time.sleep(1.0)  # let udev apply permissions
            env.Replace(UPLOAD_PORT=port)
            print(f"enter_bootloader: download mode on {port}")
            return
    print("enter_bootloader: board did not come back; hold BOOT, tap RST, then upload again")
    env.Exit(1)


env.AddPreAction("upload", before_upload)  # noqa: F821
