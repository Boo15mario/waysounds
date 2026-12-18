#!/usr/bin/env python3
#
# waysounds - sound events for the MiracleWM compositor.
#
# This is the MiracleWM counterpart of niri_sound.py (from the
# niri-sounds project, itself a port of the i38 sound script for i3).
# Where the Niri version speaks newline-delimited JSON to Niri's own
# event socket, MiracleWM exposes an i3/sway-compatible IPC: binary
# framed messages (magic "i3-ipc", uint32 LE length, uint32 LE type)
# over a unix socket named miracle-wm-ipc.<uid>.<pid>.sock in
# $XDG_RUNTIME_DIR. This script subscribes to the "window" and
# "workspace" event streams and plays a short sound per event:
#
#   window_open       a window container appears (change "new")
#   window_close      a window container goes away (change "close")
#   window_focus      a window takes focus (change "focus")
#   workspace_switch  the focused workspace changes (change "focus")
#
# Sounds are configurable: see config.example.json. Each event maps to
# either a sound file (played with paplay / aplay / sox `play`,
# whichever is found) or a raw shell command (the default map uses sox
# synth tones, mirroring niri_sound.py's built-in sounds).
#
# Like the Niri version, windows that already exist when the daemon
# starts are learned silently (via a GET_TREE walk) so a daemon
# restart does not replay an "open" sound for every window.
#
# MIT license - see LICENSE.

import glob
import json
import os
import socket
import struct
import subprocess
import sys

# ---------------------------------------------------------------- IPC --
# Minimal i3-IPC client, following the wire protocol directly (the same
# approach as the Access OS GTK shell prototype's miracle_ipc.py).

MAGIC = b"i3-ipc"
RUN_COMMAND = 0
GET_WORKSPACES = 1
SUBSCRIBE = 2
GET_TREE = 4
EVENT_MASK = 1 << 31
EVENT_WORKSPACE = EVENT_MASK | 0
EVENT_WINDOW = EVENT_MASK | 3


def find_socket(runtime_dir=None):
    """Locate the MiracleWM IPC socket. Returns a path or None."""
    rd = runtime_dir or os.environ.get("XDG_RUNTIME_DIR") or ""
    cands = sorted(glob.glob(os.path.join(rd, "miracle-wm-ipc.*.sock")))
    if cands:
        return cands[-1]
    for env in ("MIRACLE_WM_IPC", "MIRACLE_IPC_SOCKET", "SWAYSOCK", "I3SOCK"):
        val = os.environ.get(env)
        if val and os.path.exists(val):
            return val
    return None


def _read_exact(sock, n):
    data = b""
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk:
            raise ConnectionError("ipc socket closed early")
        data += chunk
    return data


def _read_msg(sock):
    header = _read_exact(sock, 14)
    if header[:6] != MAGIC:
        raise ConnectionError("bad ipc magic: %r" % header[:6])
    length, mtype = struct.unpack("<II", header[6:14])
    payload = _read_exact(sock, length) if length else b""
    return mtype, payload


def _encode(msg_type, payload):
    if isinstance(payload, str):
        payload = payload.encode("utf-8")
    return MAGIC + struct.pack("<II", len(payload), msg_type) + payload


def ipc_request(path, msg_type, payload=b""):
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.connect(path)
        sock.sendall(_encode(msg_type, payload))
        _mtype, resp = _read_msg(sock)
        return resp
    finally:
        sock.close()


# ------------------------------------------------------------- config --

DEFAULT_SOUNDS = {
    # sox synth commands, mirroring niri_sound.py's built-in sounds.
    "window_open":
        "play -nqV0 synth .25 sin 440:880 sin 480:920 remix - norm -3 pitch -500",
    "window_close":
        "play -nqV0 synth .25 sin 880:440 sin 920:480 remix - norm -3 pitch -500",
    "window_focus":
        "play -nqV0 synth .05 sq 1800 tri 2400 delay 0 .03 remix - repeat 2 "
        "echo .55 0.7 20 1 norm -12",
    # {left}/{right} are filled in per switch for stereo panning.
    "workspace_switch":
        "play -nqV0 synth pi fade 0 .25 .15 pad 0 1 reverb overdrive riaa "
        "norm -8 speed 1 remix v{left} v{right}",
}


def load_config():
    """Return the event -> sound-spec dict (defaults merged with file)."""
    sounds = {k: {"command": v} for k, v in DEFAULT_SOUNDS.items()}
    path = None
    if len(sys.argv) > 1 and sys.argv[1] == "--config":
        path = sys.argv[2]
    else:
        xdg = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
        cand = os.path.join(xdg, "waysounds", "config.json")
        if os.path.exists(cand):
            path = cand
    if path:
        try:
            with open(path) as fh:
                user = json.load(fh)
            for event, spec in user.get("sounds", {}).items():
                if isinstance(spec, str):
                    spec = {"command": spec}
                sounds[event] = spec
            log("loaded config %s" % path)
        except Exception as e:
            log("could not load config %s: %r (using defaults)" % (path, e))
    return sounds


# ------------------------------------------------------------ logging --

_log_fh = None


def log(msg):
    line = "waysounds: %s" % msg
    print(line, flush=True)
    path = os.environ.get("WAYSOUNDS_LOG")
    if path:
        global _log_fh
        try:
            if _log_fh is None:
                _log_fh = open(path, "a", buffering=1)
            _log_fh.write(line + "\n")
        except Exception:
            pass


# ------------------------------------------------------------ playback --

def play_sound_async(command):
    """Play a sound asynchronously without blocking the event loop
    (same helper shape as niri_sound.py)."""
    try:
        subprocess.Popen(
            command,
            shell=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except Exception:
        # Silently ignore sound playback errors
        pass


def play_file_async(path):
    for player in ("paplay", "aplay", "play"):
        try:
            subprocess.Popen(
                [player, path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return player
        except FileNotFoundError:
            continue
    return None


SOUNDS = {}


def play_event(event, **fmt):
    spec = SOUNDS.get(event)
    if not spec:
        return
    if "file" in spec:
        used = play_file_async(os.path.expanduser(spec["file"]))
        log("PLAY %s file=%s player=%s" % (event, spec["file"], used))
    elif "command" in spec:
        cmd = spec["command"]
        if fmt:
            try:
                cmd = cmd.format(**fmt)
            except (KeyError, IndexError):
                pass
        play_sound_async(cmd)
        log("PLAY %s cmd=%s" % (event, cmd))


# ------------------------------------------------------------- events --

known_window_ids = set()
last_workspace_key = None


def collect_window_ids(node, out):
    """Walk an i3 GET_TREE reply collecting ids of window containers."""
    if not isinstance(node, dict):
        return
    if node.get("window") is not None:
        out.add(node.get("id"))
    for key in ("nodes", "floating_nodes"):
        for child in node.get(key, []) or []:
            collect_window_ids(child, out)


def initial_sync(ipc_path):
    """Learn pre-existing windows silently, like niri_sound.py does with
    its WindowsChanged bulk event."""
    try:
        tree = json.loads(ipc_request(ipc_path, GET_TREE).decode("utf-8"))
        collect_window_ids(tree, known_window_ids)
        log("initial sync: %d existing windows" % len(known_window_ids))
    except Exception as e:
        log("initial sync failed: %r" % e)


def on_window_event(event):
    change = event.get("change")
    container = event.get("container") or {}
    cid = container.get("id")
    if change == "new":
        if cid in known_window_ids:
            return
        known_window_ids.add(cid)
        play_event("window_open")
    elif change == "close":
        known_window_ids.discard(cid)
        play_event("window_close")
    elif change == "focus":
        play_event("window_focus")


def on_workspace_event(ipc_path, event):
    global last_workspace_key
    if event.get("change") != "focus":
        return
    current = event.get("current") or {}
    key = current.get("id", current.get("name"))
    if key is None or key == last_workspace_key:
        return
    last_workspace_key = key
    # Stereo pan by workspace position, as in niri_sound.py: leftmost
    # workspace pans left, rightmost pans right.
    left = right = 0.5
    try:
        workspaces = json.loads(
            ipc_request(ipc_path, GET_WORKSPACES).decode("utf-8"))
        nums = sorted(ws.get("num", 0) for ws in workspaces)
        total = len(nums)
        num = current.get("num", 0)
        if total > 1 and num in nums:
            position = nums.index(num) / (total - 1)
            left = round(0.9 * (1.0 - position), 1)
            right = round(0.9 * position, 1)
    except Exception:
        pass
    play_event("workspace_switch", left=left, right=right)


def handle_event(ipc_path, mtype, event):
    if mtype == EVENT_WINDOW:
        on_window_event(event)
    elif mtype == EVENT_WORKSPACE:
        on_workspace_event(ipc_path, event)


# ---------------------------------------------------------------- main --

def subscribe(ipc_path):
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.connect(ipc_path)
    sock.sendall(_encode(SUBSCRIBE, json.dumps(["window", "workspace"])))
    _mtype, resp = _read_msg(sock)
    result = json.loads(resp.decode("utf-8"))
    if not result.get("success", False):
        sock.close()
        raise ConnectionError("subscribe failed: %r" % result)
    return sock


def main():
    global SOUNDS
    SOUNDS = load_config()
    ipc_path = find_socket()
    if not ipc_path:
        print("waysounds: no MiracleWM IPC socket found "
              "(looked in XDG_RUNTIME_DIR=%s)" %
              os.environ.get("XDG_RUNTIME_DIR"), file=sys.stderr)
        return 1
    log("connecting to %s" % ipc_path)
    initial_sync(ipc_path)
    # Seed the current workspace so starting the daemon is silent.
    try:
        for ws in json.loads(ipc_request(ipc_path, GET_WORKSPACES).decode()):
            if ws.get("focused"):
                global last_workspace_key
                last_workspace_key = ws.get("id", ws.get("name"))
    except Exception:
        pass
    sock = subscribe(ipc_path)
    log("subscribed to window+workspace events")
    try:
        while True:
            mtype, payload = _read_msg(sock)
            if mtype & EVENT_MASK:
                event = json.loads(payload.decode("utf-8")) if payload else {}
                handle_event(ipc_path, mtype, event)
    except KeyboardInterrupt:
        pass
    except ConnectionError as e:
        log("ipc connection ended: %s" % e)
        return 1
    finally:
        sock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
