import time
import importlib.util
from pathlib import Path

import os
import queue

import urwid

import traceback
import subprocess

from screens.system_monitor import SystemMonitorScreen
from screens.settings import SettingsScreen
from ui.touch import TouchManager


APP_TITLE = "Raspberry Pi Control Panel"

BASE_DIR = Path(__file__).resolve().parent.parent
PLUGIN_DIR = BASE_DIR / "plugins"


class App:
    def __init__(self):
        self.last_button_action_time = 0
        self.button_debounce_seconds = 0.25
    
        self.last_touch_action_time = 0
        self.touch_debounce_seconds = 0.75

        self.touch_zones = []
        self.touch_device = "/dev/input/event4"
        self.touch_manager = None
        
        self.base_widget = None

        self.palette = [
            ("header", "white,bold", "dark blue"),
            ("footer", "black", "light gray"),
            ("button", "white", "black"),
            ("button_focus", "black", "light cyan"),
            ("text", "white", "black"),
            ("warning", "yellow,bold", "black"),
            ("danger", "light red,bold", "black"),
            ("touch", "white", "light red"),
        ]

        self.screen = urwid.raw_display.Screen()
        self.screen.set_mouse_tracking()
        
        self.touch_queue = queue.Queue()
        self.touch_pipe_fd = None
        self.ignore_next_touch = False
        
        initial_widget = self.main_menu_screen()
        self.base_widget = initial_widget

        self.loop = urwid.MainLoop(
            self.main_menu_screen(),
            self.palette,
            screen=self.screen,
            unhandled_input=self.handle_global_input,
        )

        self.start_touch()

        self.touch_pipe_fd = self.loop.watch_pipe(self.process_touch_pipe)
        self.start_touch()

    # ------------------------------------------------------------------
    # App control
    # ------------------------------------------------------------------

    def run(self):
        self.loop.run()

    def exit_app(self, button=None):
        raise urwid.ExitMainLoop()

    def set_screen(self, widget):
        self.clear_pending_touches()
        # Ignore the next touch event after screen change
        self.ignore_next_touch = True
        self.last_touch_action_time = time.monotonic()
        
        self.base_widget = widget
        self.loop.widget = widget
        
    
    def handle_global_input(self, key):
        if key in ("q", "Q"):
            self.exit_app()

        if key == "esc":
            self.set_screen(self.main_menu_screen())


    def reboot_system(self):
        self.debug_log("Reboot requested")
        subprocess.Popen(["sudo", "reboot"])


    def shutdown_system(self):
        self.debug_log("Shutdown requested")
        subprocess.Popen(["sudo", "shutdown", "now"])

    # ------------------------------------------------------------------
    # Debug / touch helpers
    # ------------------------------------------------------------------

    def debug_log(self, message):
        try:
            log_path = BASE_DIR / "debug.log"
            with open(log_path, "a") as file:
                file.write(f"{time.strftime('%H:%M:%S')} - {message}\n")
        except Exception:
            pass

    def draw_touch_feedback(self, row, col, width, height, symbol):
        if isinstance(self.loop.widget, urwid.Overlay):
            return
        
        if self.base_widget is None:
            return
        
        cols, rows = self.get_terminal_size()
        
        row = max(0, min(rows - 1, row))
        col = max(0, min(cols - width, col - width // 2))
        
        #text = symbol * width #Single row feedack thingy
        #overlay_text = urwid.AttrMap(urwid.Text(text), "touch")
        #filler = urwid.Filler(overlay_text, valign="top")

        rows_widgets = [
            urwid.AttrMap(urwid.Text(symbol * width), "touch")
            for _ in range(height)
        ]
        
        overlay_widget = urwid.AttrMap(
            urwid.Pile(rows_widgets),
            "touch"
        )
        filler = urwid.Filler(overlay_widget, valign="top")
        
        overlay = urwid.Overlay(
            filler,
            self.base_widget, # ALWAYS Overlay on base
            align='left',
            width=width,
            valign='top',
            height=height,
            left=col,
            top=row,
        )
        
        self.loop.widget = overlay
        
        self.loop.set_alarm_in(0.15, self.clear_touch_feedback)



    def clear_touch_feedback(self, *_):
        # Remove overlay by restoring
        if self.base_widget is not None:
            self.loop.widget = self.base_widget
        

    def start_touch(self):
        try:
            self.touch_manager = TouchManager(self, self.touch_device)
            self.touch_manager.start()
            self.debug_log(f"Touch started on {self.touch_device}")
        except Exception as error:
            self.debug_log(f"Could not start touch: {error}")
            self.debug_log(traceback.format_exc())

    def get_terminal_size(self):
        try:
            cols, rows = self.screen.get_cols_rows()
            return cols, rows
        except Exception:
            return 80, 24

    def clear_touch_zones(self):
        self.touch_zones = []

    def add_touch_zone(self, row, col_start, col_end, callback):
        self.touch_zones.append(
            {
                "row": row,
                "col_start": col_start,
                "col_end": col_end,
                "callback": callback,
            }
        )

#    def handle_touch(self, row, col):
#        self.debug_log(f"Touch at row={row}, col={col}")
#
#        for zone in self.touch_zones:
#            row_match = abs(row - zone["row"]) <= 1
#            col_match = zone["col_start"] <= col <= zone["col_end"]
#
#            if row_match and col_match:
#                self.debug_log("Touch matched zone")
#                zone["callback"](None)
#                return
#
#            self.debug_log("Touch did not match any zone")
    def handle_touch(self, row, col):
        if self.ignore_next_touch:
            self.debug_log("Ignored first touch after screen change")
            self.ignore_next_touch = False
            return
            
        now = time.monotonic()
        
        if now - self.last_touch_action_time < self.touch_debounce_seconds:
            self.debug_log("Touch ignored due to debounce")
            return
        
        self.debug_log(f"Touch at row={row}, col={col}")
        
        for zone in self.touch_zones:
            row_match = abs(row - zone["row"]) <= 1
            col_match = zone["col_start"] <= col <= zone["col_end"]
            
            self.draw_touch_feedback(row, col, width=3, height=2, symbol="░")

            if row_match and col_match:
                self.debug_log("Touch matched zone")
                
                self.last_touch_action_time = now
                zone["callback"](None)
                return

        self.debug_log("Touch did not match any zone")
        
        
    def queue_touch(self, row, col):
        """
        Called from the touchscreen thread.
        Queues a touch event and wakes the Urwid event loop.
        """
        try:
            self.touch_queue.put((row, col))

            if self.touch_pipe_fd is not None:
                os.write(self.touch_pipe_fd, b"t")

        except Exception as error:
            self.debug_log(f"Touch queue error: {error}")
            self.debug_log(traceback.format_exc())


#    def process_touch_pipe(self, data):
#        """
#        Called inside the Urwid main loop when the touch thread wakes it.
#        Safe place to update UI.
#        """
#        try:
#            while not self.touch_queue.empty():
#                row, col = self.touch_queue.get_nowait()
#                self.handle_touch(row, col)
#        
#        except Exception as error:
#            self.debug_log(f"Touch pipe error: {error}")
#
#        return True


    def process_touch_pipe(self, data):
        try:
            while not self.touch_queue.empty():
                row, col = self.touch_queue.get_nowait()
                self.handle_touch(row, col)
                
        except urwid.ExitMainLoop:
            # Allow proper exit
            raise

        except Exception as error:
            self.debug_log(f"Touch pipe error: {error}")
            self.debug_log(traceback.format_exc())

        return True

    def touch_button(self, label, callback, row, width=34):
        """
        Creates a centered Urwid button and registers a matching touch zone.
        Use this instead of centered_button() when you want touch support.
        """
        col_start, col_end = self.get_touch_columns(button_width=width)

        self.add_touch_zone(
            row,
            col_start,
            col_end,
            callback,
        )

        return self.centered_button(
            label,
            callback,
            width=width,
        )

    def touch_back_button(self, row, width=34):
        return self.touch_button(
            "Back to Main Menu",
            lambda button: self.set_screen(self.main_menu_screen()),
            row=row,
            width=width,
        )
    
    def clear_pending_touches(self):
        try:
            while not self.touch_queue.empty():
                self.touch_queue.get_nowait()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Shared UI helpers
    # ------------------------------------------------------------------

    def make_screen(self, title, body_widgets, footer_text="Q: Quit | Esc: Back"):
        header = urwid.AttrMap(
            urwid.Text(f"  {APP_TITLE} - {title}"),
            "header",
        )

        footer = urwid.AttrMap(
            urwid.Text(f"  {footer_text}"),
            "footer",
        )

        body = urwid.Padding(
            urwid.Filler(
                urwid.Pile(body_widgets),
                valign="top",
            ),
            left=4,
            right=4,
        )

        return urwid.Frame(
            header=header,
            body=body,
            footer=footer,
        )

    def make_button(self, label, callback):
        button = urwid.Button(label)

        def debounced_callback(button_widget):
            now = time.monotonic()

            if now - self.last_button_action_time < self.button_debounce_seconds:
                return

            self.last_button_action_time = now
            callback(button_widget)

        urwid.connect_signal(button, "click", debounced_callback)

        return urwid.AttrMap(
            button,
            "button",
            focus_map="button_focus",
        )

    def centered_button(self, label, callback, width=34):
        return urwid.Padding(
            self.make_button(label, callback),
            width=width,
            align="center",
        )

    def back_button(self):
        return self.centered_button(
            "Back to Main Menu",
            lambda button: self.set_screen(self.main_menu_screen()),
        )

    def divider(self):
        return urwid.Divider()

    def get_touch_columns(self, button_width):
        cols, rows = self.get_terminal_size()
        col_start = max(0, cols // 2 - button_width // 2)
        col_end = min(cols - 1, col_start + button_width)
        return col_start, col_end

    # ------------------------------------------------------------------
    # Main menu
    # ------------------------------------------------------------------

    def main_menu_screen(self):
        self.clear_touch_zones()

        col_start, col_end = self.get_touch_columns(button_width=34)

        self.add_touch_zone(
            3,
            col_start,
            col_end,
            lambda button: self.show_system_monitor(),
        )

        self.add_touch_zone(
            5,
            col_start,
            col_end,
            lambda button: self.show_plugins_menu(),
        )

        self.add_touch_zone(
            7,
            col_start,
            col_end,
            lambda button: self.show_settings(),
        )

        self.add_touch_zone(
            9,
            col_start,
            col_end,
            lambda button: self.show_exit_menu(),
        )

        body = [
            urwid.Text("Main Menu", align="center"),
            self.divider(),

            self.centered_button(
                "System Monitor",
                lambda button: self.show_system_monitor(),
            ),
            self.divider(),

            self.centered_button(
                "Plugins",
                lambda button: self.show_plugins_menu(),
            ),
            self.divider(),

            self.centered_button(
                "Settings",
                lambda button: self.show_settings(),
            ),
            self.divider(),

            self.centered_button(
                "Exit",
                lambda button: self.show_exit_menu(),
            ),
        ]

        return self.make_screen(
            "Main Menu",
            body,
            footer_text="Touch screen or use keyboard | Q: Quit",
        )

    # ------------------------------------------------------------------
    # Exit Menu
    # ------------------------------------------------------------------

    def show_exit_menu(self, button=None):
        self.debug_log(f"Exit Menu Entered")
        self.last_touch_action_time = time.monotonic()
        self.clear_touch_zones()

        col_start, col_end = self.get_touch_columns(button_width=34)

        # Register touch zones
        self.add_touch_zone(3, col_start, col_end, lambda b: self.exit_app())
        self.add_touch_zone(5, col_start, col_end, lambda b: self.reboot_system())
        self.add_touch_zone(7, col_start, col_end, lambda b: self.shutdown_system())
        self.add_touch_zone(9, col_start, col_end, lambda b: self.set_screen(self.main_menu_screen()))

        body = [
            urwid.Text("Exit Options", align="center"),
            urwid.Divider(),

            self.centered_button(
                "Quit Program",
                lambda button: self.exit_app(),
            ),
            urwid.Divider(),

            self.centered_button(
                "Reboot System",
                lambda button: self.reboot_system(),
            ),
            urwid.Divider(),

            self.centered_button(
                "Shutdown System",
                lambda button: self.shutdown_system(),
            ),
            urwid.Divider(),

            self.centered_button(
                "Cancel",
                lambda button: self.set_screen(self.main_menu_screen()),
            ),
        ]

        self.set_screen(
            self.make_screen(
                "Exit",
                body,
                footer_text="Select action | Touch or keyboard",
            )
        )



    # ------------------------------------------------------------------
    # Built-in screens
    # ------------------------------------------------------------------

    def show_system_monitor(self, button=None):
        self.clear_touch_zones()

        screen = SystemMonitorScreen(self)
        self.set_screen(screen.build())
        self.loop.set_alarm_in(1, screen.refresh)

    def show_settings(self, button=None):
        self.clear_touch_zones()

        screen = SettingsScreen(self)
        self.set_screen(screen.build())

    # ------------------------------------------------------------------
    # Plugin discovery
    # ------------------------------------------------------------------

    def discover_plugins(self):
        plugins = []

        if not PLUGIN_DIR.exists():
            PLUGIN_DIR.mkdir(parents=True, exist_ok=True)
            return plugins

        for file_path in sorted(PLUGIN_DIR.glob("*.py")):
            if file_path.name.startswith("_"):
                continue

            plugin = self.load_plugin(file_path)
            plugins.append(plugin)

        return plugins

    def load_plugin(self, file_path):
        module_name = file_path.stem

        try:
            spec = importlib.util.spec_from_file_location(module_name, file_path)

            if spec is None or spec.loader is None:
                raise ImportError("Could not create module spec")

            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            if not hasattr(module, "PLUGIN_NAME"):
                raise AttributeError("Missing required item: PLUGIN_NAME")

            if not hasattr(module, "run") and not hasattr(module, "build_screen"):
                raise AttributeError(
                    "Plugin must define either run() or build_screen(app)"
                )

            return {
                "name": module.PLUGIN_NAME,
                "description": getattr(module, "PLUGIN_DESCRIPTION", ""),
                "module": module,
                "error": None,
            }

        except Exception as error:
            return {
                "name": f"{module_name} - ERROR",
                "description": str(error),
                "module": None,
                "error": str(error),
            }

    # ------------------------------------------------------------------
    # Plugin menu
    # ------------------------------------------------------------------

    def show_plugins_menu(self, button=None):
        self.clear_touch_zones()

        plugins = self.discover_plugins()
        col_start, col_end = self.get_touch_columns(button_width=60)

        body = [
            urwid.Text("Plugins", align="center"),
            self.divider(),
            urwid.Text("Select a plugin to run:", align="center"),
            self.divider(),
        ]

        current_row = 5

        if not plugins:
            body.extend(
                [
                    urwid.Text("No plugins found.", align="center"),
                    urwid.Text(f"Plugin folder: {PLUGIN_DIR}", align="center"),
                    self.divider(),
                ]
            )

        for plugin in plugins:
            label = plugin["name"]

            if plugin["description"]:
                label += f" - {plugin['description']}"

            self.add_touch_zone(
                current_row,
                col_start,
                col_end,
                lambda button, p=plugin: self.run_plugin(p),
            )

            body.append(
                self.centered_button(
                    label,
                    lambda button, p=plugin: self.run_plugin(p),
                    width=60,
                )
            )
            body.append(self.divider())

            current_row += 2

        self.add_touch_zone(
            current_row,
            col_start,
            col_end,
            lambda button: self.set_screen(self.main_menu_screen()),
        )

        body.append(self.touch_back_button(row=current_row))

        self.set_screen(
            self.make_screen(
                "Plugins",
                body,
                footer_text="Plugins are loaded from /plugins | Esc: Back | Q: Quit",
            )
        )

    def run_plugin(self, plugin):
        self.clear_touch_zones()

        if plugin["module"] is None:
            self.show_message(
                "Plugin Error",
                plugin.get("error", "Unknown plugin load error."),
            )
            return

        try:
            module = plugin["module"]

            if hasattr(module, "build_screen"):
                screen = module.build_screen(self)
                self.set_screen(screen)
                return

            if hasattr(module, "run"):
                result = module.run()

                if result is None:
                    result = "Plugin completed successfully."

                self.show_message(plugin["name"], str(result))
                return

            self.show_message(
                "Plugin Error",
                "Plugin has no run() or build_screen(app) function.",
            )

        except Exception as error:
            self.show_message(
                "Plugin Error",
                str(error),
            )

    # ------------------------------------------------------------------
    # Generic message screen
    # ------------------------------------------------------------------

    def show_message(self, title, message):
        self.clear_touch_zones()

        col_start, col_end = self.get_touch_columns(button_width=34)

        self.add_touch_zone(
            5,
            col_start,
            col_end,
            lambda button: self.show_plugins_menu(),
        )

        self.add_touch_zone(
            7,
            col_start,
            col_end,
            lambda button: self.set_screen(self.main_menu_screen()),
        )

        body = [
            urwid.Text(title, align="center"),
            self.divider(),
            urwid.Text(str(message)),
            self.divider(),
            self.centered_button(
                "Back to Plugins",
                lambda button: self.show_plugins_menu(),
            ),
            self.divider(),
            self.touch_back_button(row=9),
        ]

        self.set_screen(
            self.make_screen(
                title,
                body,
                footer_text="Esc: Main Menu | Q: Quit",
            )
        )
    

