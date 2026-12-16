# BookUI

BookUI is an experimental, terminal-based control panel for a Raspberry Pi. The original idea is to run it on a Raspberry Pi Zero 2 with an 800x640 touchscreen and build the device into a book - hence the name.

The interface is written with [Urwid](https://urwid.org/). It is a text UI, not a graphical touchscreen application; the display and terminal need to be configured separately. The Pi Zero 2 and 800x640 display are the intended target, but this repository does not include display setup or calibration instructions.

## What it can do

- Show CPU, memory, root-disk usage, uptime, and CPU temperature when the system reports it. Values refresh about once per second.
- Accept keyboard input and touchscreen input from a Linux input event device.
- Load Python plugins from `plugins/`. Included examples show the current time, hostname/IP information, and simple text output.
- Offer quit, reboot, and shutdown actions. Reboot and shutdown invoke system commands and need suitable system permissions.

The Settings screen is currently a placeholder, and touchscreen setup is basic: the input-device path is currently set to `/dev/input/event4` in `ui/app.py`.

## Requirements

- Linux and Python 3
- A terminal that can run Urwid
- For touchscreen input, a readable Linux input event device

## Run

From the project directory:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

Keyboard input works without configuring a touchscreen. Touchscreen input will not work until you manually set `touch_device` in `ui/app.py` to the correct `/dev/input/event*` path for your display. The default is `/dev/input/event4`; the user running BookUI must have permission to read the selected device.

## Controls

- Use the keyboard to navigate and activate buttons.
- Press `Esc` to return to the main menu.
- Press `Q` to quit.
- Touchscreen buttons are supported when the correct input device is configured.

## Plugins

Place a `.py` file in `plugins/`. Files beginning with `_` are ignored. A basic plugin defines `PLUGIN_NAME` and either `run()` or `build_screen(app)`:

```python
PLUGIN_NAME = "Example"
PLUGIN_DESCRIPTION = "A short description"

def run():
    return "Result text"
```

`run()` can return text to show in the UI. For a custom screen, define `build_screen(app)` and return an Urwid widget; the `app` object provides shared helpers such as `make_screen()` and `touch_button()`. See the example plugins in `plugins/`.
