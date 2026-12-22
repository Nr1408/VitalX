"""Windows desktop window for a VitalX dashboard."""

from __future__ import annotations

import html
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

import webview
from webview.menu import Menu, MenuAction

SETTINGS_FILE = Path(os.getenv("LOCALAPPDATA", Path.home())) / "VitalX" / "desktop.json"


def dashboard_url(value: str) -> str:
    value = value.strip()
    parsed = urlsplit(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Enter a full http:// or https:// dashboard address.")
    return value


def load_address() -> str:
    try:
        return dashboard_url(json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))["url"])
    except (OSError, ValueError, KeyError, TypeError):
        return ""


def save_address(value: str) -> str:
    value = dashboard_url(value)
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps({"url": value}, indent=2), encoding="utf-8")
    return value


def main() -> None:
    address = load_address()
    dashboard = webview.create_window(
        "VitalX", url=address or None,
        html=None if address else "<html><body style='font:16px sans-serif;background:#10151e;color:white;padding:32px'>Choose the dashboard address from the VitalX menu.</body></html>",
        width=1280, height=850, min_size=(850, 600),
    )

    def open_settings() -> None:
        current = html.escape(load_address(), quote=True)

        class Settings:
            def save(self, value: str) -> str:
                try:
                    url = save_address(value)
                except (ValueError, OSError) as exc:
                    return str(exc)
                dashboard.load_url(url)
                settings_window.destroy()
                return ""

        page = f"""<!doctype html><html><head><meta charset="utf-8">
        <style>body{{font:16px system-ui;background:#10151e;color:#eef2ff;padding:24px}}
        input{{width:100%;box-sizing:border-box;padding:10px;margin:10px 0}}
        button{{padding:10px 20px;cursor:pointer}} #message{{color:#ffb4ab}}</style>
        </head><body><h2>Dashboard address</h2><label for="url">VitalX URL</label>
        <input id="url" value="{current}" placeholder="https://your-dashboard.example">
        <button id="save">Save and open</button><p id="message"></p>
        <script>document.getElementById('save').onclick = async function() {{
          const result = await pywebview.api.save(document.getElementById('url').value);
          document.getElementById('message').textContent = result;
        }};</script></body></html>"""
        settings_window = webview.create_window(
            "VitalX settings", html=page, js_api=Settings(),
            width=560, height=300, resizable=False,
        )

    menu = [Menu("VitalX", [MenuAction("Change dashboard address", open_settings)])]
    webview.start(open_settings if not address else None, menu=menu)


if __name__ == "__main__":
    main()
