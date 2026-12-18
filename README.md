# waysounds

Sound events for MiracleWM, driven by its i3 IPC event stream — window, workspace, and focus events — for the Access OS WM edition.

## Why

Audible feedback for window and workspace changes is a real accessibility aid: you hear a window open, close, or take focus instead of having to poll the screen. niri-sounds does this for the Niri compositor by listening on Niri's event socket; waysounds is the MiracleWM counterpart, subscribing to MiracleWM's i3 IPC event stream instead.

## Design notes

- Python; subscribes to the MiracleWM i3 IPC socket's event stream (window / workspace / focus events).
- Playback through sox (`play`) or `aplay`, following the niri-sounds model.
- Same sound-event concept as niri-sounds, different compositor backend — the two stay separate repos because their event sources differ.

## Status

Initial scaffold — no code yet.

## License

MIT — see [LICENSE](LICENSE).
