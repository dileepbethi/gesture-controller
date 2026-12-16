# Gesture-Based Windows Application Controller

## Setup (Windows, Python 3.10+) https://dileepbethi.github.io/gesture-controller/
```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## How it works now — left palm is a toggle switch
Bare poses don't fire actions. Left open palm is a persistent ON/OFF switch,
not a per-action arming step (`core/state_machine.py`):

1. **OFF** — nothing fires. Hold left open palm for `palm_toggle_hold_ms`
   (default 500 ms) → switches **ON**.
2. **ON** — you can put the left hand down; it does not need to stay in
   frame. Any mapped gesture on either hand fires on its own
   (`gesture_hold_ms`, default 600 ms) hold — no re-arming between actions.
3. Hold left open palm again for `palm_toggle_hold_ms` → switches back
   **OFF**. (You must fully release the open-palm pose between the ON-hold
   and the OFF-hold — holding it continuously doesn't rapid-toggle.)
4. A **"Force Switch OFF"** button in the GUI works as a manual kill switch
   independent of gesture detection, for when you just want it off now.

Trade-off worth knowing: with per-action re-arming removed, the only guard
against an accidental fire while ON is that gesture's own hold timer. If you
get stray fires during long ON sessions, raise `gesture_hold_ms` rather than
bringing back a re-arm step.

## Gesture map

**Left hand** (system/window operations):
| Gesture | Action |
|---|---|
| Thumbs up | Volume up |
| Thumbs down | Volume down |
| Index finger, rotate clockwise | Brightness up (per ~200° of rotation, tune via Settings) |
| Index finger, rotate counter-clockwise | Brightness down |
| Middle + ring + pinky | Open File Explorer |
| Ring + pinky | Open Command Prompt |
| Pinky only | Show desktop (Win+D) |
| Index + middle together (touching) | Alt+Tab |
| Index + middle spread (peace) | Screenshot |

**Right hand** (app launching):
| Gesture | Action |
|---|---|
| Thumb only | Chrome |
| Thumb + pinky | New Chrome tab (sends Ctrl+T — see limitation below) |
| Index only | WhatsApp Web |
| Middle only | YouTube |
| Ring + pinky | Spotify Web Player |
| Pinky only | Discord Web |
| All 5 fingers open | Launches all 5 apps above at once |

## Known limitations / assumptions I made
- **Peace vs. Alt+Tab** share the identical finger-open pattern
  (`[0,1,1,0,0]`) and are told apart only by the pixel gap between the index
  and middle fingertips (`finger_together_ratio` in Settings, default 0.35 of
  hand size). [Likely] this is the single most failure-prone gesture pair in
  the set — if you get misfires, either widen the deliberate gap you make
  between fingers, or remap one of the two gestures to a different pattern.
- **"All 5 fingers open → all 5 apps"** — you didn't specify what "open"
  meant here beyond your listed 5 apps, so I mapped it to launching Chrome +
  WhatsApp + YouTube + Spotify + Discord together. Change `R_OPEN_ALL` in
  `data/config.json` if that's not what you wanted.
- **"New tab in Chrome"** sends Ctrl+T, which only works if a Chrome window
  is already focused. If Chrome isn't running, this does nothing useful yet —
  it doesn't fall back to launching Chrome first. Worth fixing if you use
  this gesture often.
- **Rotation-to-brightness** accumulates signed angle of the wrist→index-tip
  vector while the index-only pose is held; a full step fires every
  `rotation_degree_threshold` degrees (default 200°, i.e. a bit more than
  half a turn) within a `rotation_window_s` rolling window (default 2 s).
  [Guessing] both numbers — they're untested against a real camera and will
  need tuning; if brightness changes feel unresponsive, lower the threshold
  or lengthen the window.
- **Left/Right handedness** comes from MediaPipe's handedness classifier,
  which assumes a mirror/selfie-style image (which `flip_horizontal: true`
  gives it). If gestures fire on the wrong hand, that's the first thing to
  check.
- Brightness control still needs the optional `wmi` package (not in
  requirements.txt) and only works on monitors that expose WMI brightness
  methods — most external monitors don't, most laptop panels do.
- No custom-gesture-creation UI yet (recording a new pattern from the live
  feed). Adding a gesture today means editing `gesture_database.py` +
  `data/config.json` directly.

## Tuning
Everything above is adjustable from the **Settings** tab (palm-toggle hold,
gesture hold, together-ratio, rotation threshold) without touching code —
changes save to `data/config.json` and restart the capture thread.
