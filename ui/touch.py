import threading
import time
from evdev import InputDevice, ecodes


class TouchManager:
    def __init__(self, app, device_path):
        self.app = app
        self.device_path = device_path
        self.running = False
        self.thread = None

        self.x = None
        self.y = None
        self.touching = False

        # Default ranges. These are often correct, but can be adjusted.
        self.min_x = 0
        self.max_x = 4095
        self.min_y = 0
        self.max_y = 4095

    def start(self):
        self.running = True
        self.thread = threading.Thread(target=self._read_loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False

    def _read_loop(self):
        try:
            device = InputDevice(self.device_path)

            abs_x = device.absinfo(ecodes.ABS_X)
            abs_y = device.absinfo(ecodes.ABS_Y)

            if abs_x:
                self.min_x = abs_x.min
                self.max_x = abs_x.max

            if abs_y:
                self.min_y = abs_y.min
                self.max_y = abs_y.max

            for event in device.read_loop():
                if not self.running:
                    break

                if event.type == ecodes.EV_ABS:
                    if event.code == ecodes.ABS_X:
                        self.x = event.value
                    elif event.code == ecodes.ABS_Y:
                        self.y = event.value

                elif event.type == ecodes.EV_KEY:
                    if event.code == ecodes.BTN_TOUCH:
                        if event.value == 1:
                            self.touching = True
                        elif event.value == 0:
                            self.touching = False
                            self._handle_touch_release()

        except Exception as error:
            self.app.debug_log(f"Touch error: {error}")

    def _handle_touch_release(self):
        if self.x is None or self.y is None:
            return

        cols, rows = self.app.get_terminal_size()

        col = self._scale(self.x, self.min_x, self.max_x, 0, cols - 1)
        row = self._scale(self.y, self.min_y, self.max_y, 0, rows - 1)

        self.app.queue_touch(row, col)

    def _scale(self, value, old_min, old_max, new_min, new_max):
        if old_max == old_min:
            return new_min

        scaled = (value - old_min) / (old_max - old_min)
        scaled = max(0, min(1, scaled))

        return int(new_min + scaled * (new_max - new_min))
        