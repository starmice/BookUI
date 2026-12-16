# Plugin Format

Plugins go in the `plugins/` folder.

## Simple plugin

```python
PLUGIN_NAME = "Example"
PLUGIN_DESCRIPTION = "Optional description"

def run():
    return "Result text"
```

## Full Screen Plugin Example

```python
PLUGIN_NAME = "Example Screen"
PLUGIN_DESCRIPTION = "Optional description"

def build_screen(app):
    import urwid

    body = [
        urwid.Text("Example Screen", align="center"),
        urwid.Divider(),
        app.back_button(),
    ]

    return app.make_screen("Example Screen", body)
```
