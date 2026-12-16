import urwid


class SettingsScreen:
    def __init__(self, app):
        self.app = app

    def build(self):
        body = [
            urwid.Text("Settings", align="center"),
            urwid.Divider(),
            urwid.Text("Settings placeholder."),
            urwid.Text("You can add configuration options here later."),
            urwid.Divider(),
            self.app.touch_back_button(row=7),
        ]

        return self.app.make_screen("Settings", body)
    

