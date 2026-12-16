PLUGIN_NAME = "Network Tools"
PLUGIN_DESCRIPTION = "Basic network information"


def build_screen(app):
    import urwid
    import socket

    app.clear_touch_zones()

    hostname_text = urwid.Text("")
    ip_text = urwid.Text("")

    def refresh_info(button=None):
        hostname = socket.gethostname()

        try:
            ip_address = socket.gethostbyname(hostname)
        except Exception:
            ip_address = "Unavailable"

        hostname_text.set_text(f"Hostname:   {hostname}")
        ip_text.set_text(f"IP address: {ip_address}")

    refresh_info()

    body = [
        urwid.Text("Network Tools", align="center"),
        urwid.Divider(),
        hostname_text,
        ip_text,
        urwid.Divider(),

        app.touch_button(
            "Refresh",
            refresh_info,
            row=6,
            width=34,
        ),

        urwid.Divider(),

        app.touch_button(
            "Back to Plugins",
            lambda button: app.show_plugins_menu(),
            row=8,
            width=34,
        ),

        urwid.Divider(),

        app.touch_button(
            "Back to Main Menu",
            lambda button: app.set_screen(app.main_menu_screen()),
            row=10,
            width=34,
        ),
    ]

    return app.make_screen(
        "Network Tools",
        body,
        footer_text="Touch screen or use keyboard | Esc: Main Menu | Q: Quit",
    )
    


