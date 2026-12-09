#!/usr/bin/env python3
"""Bridge the CYD Media Remote's bass/treble sliders to the PipeWire "CYD EQ" filter.

Three jobs, in one loop:
1. Serial: read "EQ bass=<dB> treble=<dB>" lines from the board and set the gains on the
   filter-chain node with pw-cli. On (re)connect it sends "?" so the board reports its values.
2. Routing: WirePlumber only puts a smart filter in front of the output its
   filter.smart.target names. The default output changes (Bluetooth <-> speakers), and a
   Bluetooth output is itself a smart filter in front of an internal node, so a fixed target
   can't follow it. Every few seconds this resolves the real device behind the default output
   and writes it into the "filters" metadata for the EQ node.

3. Clock: sends "TIME <local seconds>" on connect and every minute, for the board's
   screensaver clock (the board has no clock of its own).

No dependencies beyond Python and the PipeWire CLI tools (pw-cli, pw-dump, pw-metadata).
"""

import glob
import json
import os
import re
import select
import subprocess
import sys
import termios
import time

EQ_NODE = "cyd_eq.input"
EQ_SMART_NAME = "cyd-eq"  # filter.smart.name in cyd-eq.conf
PRODUCT = "CYD Media Remote"
LINE_RE = re.compile(r"^EQ bass=(-?\d+) treble=(-?\d+)$")
ROUTE_EVERY = 3.0  # seconds
TIME_EVERY = 60.0  # seconds; also re-syncs after a DST change

PW = {tool: (f"/usr/bin/{tool}" if os.path.exists(f"/usr/bin/{tool}") else tool)
      for tool in ("pw-cli", "pw-dump", "pw-metadata")}


def log(msg):
    print(msg, flush=True)


# ---- PipeWire --------------------------------------------------------------------

def pw_nodes_and_default():
    """Return ({node.name: (id, props)}, default sink name or None)."""
    out = subprocess.run([PW["pw-dump"]], capture_output=True, text=True, timeout=10).stdout
    objs = json.loads(out or "[]")
    nodes, default = {}, None
    for o in objs:
        if o.get("type") == "PipeWire:Interface:Node":
            props = (o.get("info") or {}).get("props") or {}
            if "node.name" in props:
                nodes[props["node.name"]] = (o["id"], props)
        elif (o.get("type") == "PipeWire:Interface:Metadata"
              and (o.get("props") or {}).get("metadata.name") == "default"):
            for m in o.get("metadata") or []:
                if m.get("key") == "default.audio.sink":
                    default = (m.get("value") or {}).get("name")
    return nodes, default


def resolve_device(nodes, name):
    """Follow a smart-filter output (e.g. Bluetooth's loopback) to the node it really feeds."""
    entry = nodes.get(name)
    if not entry:
        return None
    _, props = entry
    raw = props.get("filter.smart.target")
    if not props.get("filter.smart") or not raw:
        return name
    rules = json.loads(raw) if isinstance(raw, str) else raw
    for cand, (_, p) in nodes.items():
        if cand == name or p.get("node.link-group"):
            continue
        if all(str(p.get(k)).lower() == str(v).lower() for k, v in rules.items()):
            return cand
    return None


def set_gains(bass, treble):
    params = f'{{ params = [ "bass:Gain" {float(bass)} "treble:Gain" {float(treble)} ] }}'
    r = subprocess.run([PW["pw-cli"], "set-param", EQ_NODE, "Props", params],
                       capture_output=True, text=True, timeout=5)
    if r.returncode != 0 or "rror" in r.stderr:
        log(f"pw-cli set-param failed (is the CYD EQ filter running?): {r.stderr.strip()}")
        return False
    return True


class Router:
    def __init__(self):
        self.applied = None  # (eq node id, target name, BT layer id or None) last written

    def tick(self):
        try:
            nodes, default = pw_nodes_and_default()
        except (subprocess.SubprocessError, json.JSONDecodeError) as e:
            log(f"pw-dump failed: {e}")
            return None
        eq = nodes.get(EQ_NODE)
        if not eq or not default or default == EQ_NODE:
            return None
        target = resolve_device(nodes, default)
        if not target:
            return eq[0]
        # A Bluetooth output is its own smart filter in front of the device. Both filters then
        # target the device, and the EQ must come FIRST (stream -> EQ -> BT layer -> device).
        # The other order relinks the BT layer's own stream on every play/pause, which flips
        # the headset mute. WirePlumber's sort only reliably honours an "after" list on the
        # filter that should come second, so it goes on the BT layer.
        wrapper = nodes[default][0] if default != target else None
        state = (eq[0], target, wrapper)
        if self.applied != state:
            meta = [PW["pw-metadata"], "-n", "filters"]
            if wrapper is not None:
                subprocess.run(meta + [str(wrapper), "filter.smart.after",
                                       json.dumps([EQ_SMART_NAME]), "Spa:String:JSON"],
                               capture_output=True, timeout=5)
            subprocess.run(meta + [str(eq[0]), "filter.smart.target",
                                   json.dumps({"node.name": target}), "Spa:String:JSON"],
                           capture_output=True, timeout=5)
            where = f"{default} -> {target}" if wrapper is not None else target
            log(f"EQ routed in front of {where}")
            self.applied = state
        return eq[0]


# ---- clock -------------------------------------------------------------------------

def time_line(now=None):
    """'TIME <n>' where n is local wall-clock seconds since 1970-01-01 00:00 local time.

    The board only needs to show the time, so the host does the time-zone and DST work."""
    now = time.time() if now is None else now
    return f"TIME {int(now) + time.localtime(now).tm_gmtoff}\n".encode()


# ---- serial -------------------------------------------------------------------------

def find_port():
    if os.path.exists("/dev/cyd-media-remote"):
        return "/dev/cyd-media-remote"
    for tty in glob.glob("/sys/class/tty/ttyACM*"):
        dev = os.path.realpath(os.path.join(tty, "device"))
        for d in (dev, os.path.dirname(dev)):
            try:
                with open(os.path.join(d, "product")) as f:
                    if f.read().strip() == PRODUCT:
                        return "/dev/" + os.path.basename(tty)
            except OSError:
                pass
    return None


def open_port(path):
    fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    attrs = termios.tcgetattr(fd)
    attrs[0] = 0                     # iflag
    attrs[1] = 0                     # oflag
    attrs[3] = 0                     # lflag: raw, no echo
    attrs[2] |= termios.CREAD | termios.CLOCAL
    termios.tcsetattr(fd, termios.TCSANOW, attrs)
    return fd


def main():
    router = Router()
    fd, buf = None, b""
    gains = None          # last (bass, treble) from the board
    gains_on = None       # EQ node id the gains were last applied to
    next_route = 0.0
    next_time = 0.0

    while True:
        now = time.monotonic()
        if now >= next_route:
            next_route = now + ROUTE_EVERY
            eq_id = router.tick()
            # The filter process restarted (new node id): re-apply the last gains.
            if gains and eq_id is not None and eq_id != gains_on and set_gains(*gains):
                gains_on = eq_id

        if fd is None:
            path = find_port()
            if path:
                try:
                    fd = open_port(path)
                    os.write(fd, b"?\n")
                    next_time = 0.0
                    log(f"connected to {path}")
                except OSError as e:
                    log(f"cannot open {path}: {e}")
                    fd = None
            if fd is None:
                time.sleep(1)
                continue

        try:
            if now >= next_time:
                next_time = now + TIME_EVERY
                os.write(fd, time_line())
            ready, _, _ = select.select([fd], [], [], 0.5)
            if not ready:
                continue
            chunk = os.read(fd, 256)
            if not chunk:
                raise OSError("port closed")
        except OSError as e:
            log(f"board disconnected ({e}); waiting for it")
            os.close(fd)
            fd, buf = None, b""
            continue

        buf += chunk
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            text = line.decode(errors="replace").strip()
            m = LINE_RE.match(text)
            if not m and text:
                log(f"board: {text}")
            if m:
                gains = (int(m.group(1)), int(m.group(2)))
                if set_gains(*gains):
                    gains_on = router.applied[0] if router.applied else None
                    log(f"bass {gains[0]:+d} dB  treble {gains[1]:+d} dB")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
