# waysounds

Sound events for MiracleWM, driven by its i3 IPC event stream — window, workspace, and focus events — for the Access OS WM edition.

## Why

Audible feedback for window and workspace changes is a real accessibility aid: you hear a window open, close, or take focus instead of having to poll the screen. niri-sounds does this for the Niri compositor by listening on Niri's event socket; waysounds is the MiracleWM counterpart, subscribing to MiracleWM's i3 IPC event stream instead.

## How it differs from the Niri version

- **Event source.** niri-sounds speaks newline-delimited JSON to Niri's own socket (`$NIRI_SOCKET`). waysounds speaks the i3 IPC wire protocol (magic `i3-ipc`, uint32 LE length/type framing) to MiracleWM's socket, discovered by globbing `$XDG_RUNTIME_DIR/miracle-wm-ipc.*.sock`.
- **Event model.** i3 IPC delivers typed event messages: `window` events with changes `new` / `close` / `focus`, and `workspace` events with change `focus`. Niri's extra events (overview toggle, bulk `WindowsChanged` sync) have no i3 equivalent; the "learn existing windows silently" behaviour is reproduced with a `GET_TREE` walk at startup instead.
- **Sounds are data, not code.** The Niri script hard-codes its sox synth commands per event. waysounds keeps equivalent defaults but lets every event be remapped in a config file to a sound file or an arbitrary command.

## Events

| Event              | Trigger                                   | Default sound                          |
|--------------------|-------------------------------------------|----------------------------------------|
| `window_open`      | window event, change `new`                | ascending sweep (440→880 Hz)           |
| `window_close`     | window event, change `close`              | descending sweep (880→440 Hz)          |
| `window_focus`     | window event, change `focus`              | short double blip                      |
| `workspace_switch` | workspace event, change `focus`           | reverb tone, stereo-panned by position |

For `workspace_switch`, the tokens `{left}` and `{right}` in the command are replaced with pan gains (0.0–0.9) computed from the workspace's position among all workspaces, like the Niri version's spatial audio.

## Configuration

Copy `config.example.json` to `~/.config/waysounds/config.json` (or pass `--config PATH`). Each event maps to either:

- `{"file": "~/sounds/open.wav"}` — played with `paplay`, `aplay`, or sox `play`, whichever exists; or
- `{"command": "play -nqV0 synth ..."}` — run through the shell; or
- a plain string, treated as a command.

Events not mentioned keep their defaults. Set an event's command to `true` to silence it.

Every played sound is logged to stdout as `waysounds: PLAY <event> ...`; set the `WAYSOUNDS_LOG` environment variable to also append those lines to a file.

## Running

Start it with the session, e.g. from MiracleWM's config:

```yaml
startup_apps:
  - cmd: /path/to/waysounds.py
```

Dependencies: Python 3, and sox (for the default synth sounds) or sound files plus `paplay`/`aplay`. No third-party Python modules.

## Status

First working version, tested in a VM against miracle-wm 0.11.0 (Fedora 45 MiracleWM spin): the daemon connected to the IPC socket, and workspace-switch and window-open events produced logged sound plays. See the project notes in the Access OS tree for the test log.

## License

MIT — see [LICENSE](LICENSE). The approach and default synth sounds follow niri-sounds / the i38 sound script tradition; this implementation is original to this repo.
