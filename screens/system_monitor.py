import time
import psutil
import urwid


class SystemMonitorScreen:
    def __init__(self, app):
        self.app = app

        self.cpu_text = urwid.Text("")
        self.memory_text = urwid.Text("")
        self.disk_text = urwid.Text("")
        self.temp_text = urwid.Text("")
        self.uptime_text = urwid.Text("")

    def build(self):
        body = [
            urwid.Text("System Monitor", align="center"),
            urwid.Divider(),
            self.cpu_text,
            self.memory_text,
            self.disk_text,
            self.temp_text,
            self.uptime_text,
            urwid.Divider(),
            self.app.make_button("Refresh Now", lambda button: self.update_values()),
            urwid.Divider(),
            self.app.touch_back_button(12),
        ]

        self.update_values()

        return self.app.make_screen(
            "System Monitor",
            body,
            footer_text="Auto-refresh every second | Esc: Back | Q: Quit",
        )

    def update_values(self):
        cpu = psutil.cpu_percent(interval=None)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage("/")
        uptime_seconds = time.time() - psutil.boot_time()

        self.cpu_text.set_text(f"CPU usage:     {cpu:.1f}%")
        self.memory_text.set_text(f"Memory usage:  {memory.percent:.1f}%")
        self.disk_text.set_text(f"Disk usage:    {disk.percent:.1f}%")
        self.uptime_text.set_text(f"Uptime:        {self.format_uptime(uptime_seconds)}")

        temp = self.get_cpu_temperature()

        if temp is None:
            self.temp_text.set_text("CPU temp:      Not available")
        else:
            self.temp_text.set_text(f"CPU temp:      {temp:.1f} °C")

    def refresh(self, loop, user_data):
        self.update_values()
        loop.set_alarm_in(1, self.refresh)

    def get_cpu_temperature(self):
        try:
            temps = psutil.sensors_temperatures()

            if "cpu_thermal" in temps:
                return temps["cpu_thermal"][0].current

            for entries in temps.values():
                if entries:
                    return entries[0].current

        except Exception:
            return None

        return None

    def format_uptime(self, seconds):
        seconds = int(seconds)
        days = seconds // 86400
        hours = seconds % 86400 // 3600
        minutes = seconds % 3600 // 60

        return f"{days}d {hours}h {minutes}m"
        
    


