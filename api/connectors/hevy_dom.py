"""Read a rendered Hevy page with a standalone headless Chromium executable."""

from __future__ import annotations

import os
import subprocess
import tarfile
import tempfile
import threading
from html.parser import HTMLParser
from pathlib import Path

_BROWSER_LOCK = threading.Lock()
_VOID_TAGS = frozenset("area base br col embed hr img input link meta param source track wbr".split())


class Element:
    def __init__(self, tag: str, parent: Element | None = None):
        self.tag = tag
        self.parent = parent
        self.children: list[Element | str] = []

    @property
    def elements(self) -> list[Element]:
        return [child for child in self.children if isinstance(child, Element)]

    def text(self, separator: str = "") -> str:
        parts = [child.text(separator) if isinstance(child, Element) else child for child in self.children]
        return separator.join(part for part in parts if part).strip()

    def find_all(self, tag: str) -> list[Element]:
        matches = [self] if self.tag == tag else []
        for child in self.elements:
            matches.extend(child.find_all(tag))
        return matches

    def first(self, tag: str) -> Element | None:
        return next(iter(self.find_all(tag)), None)


class Document(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Element("document")
        self.current = self.root

    def handle_starttag(self, tag, attrs):
        node = Element(tag, self.current)
        self.current.children.append(node)
        if tag not in _VOID_TAGS:
            self.current = node

    def handle_startendtag(self, tag, attrs):
        self.current.children.append(Element(tag, self.current))

    def handle_endtag(self, tag):
        node = self.current
        while node.parent:
            if node.tag == tag:
                self.current = node.parent
                return
            node = node.parent

    def handle_data(self, data):
        self.current.children.append(data)


def extract_exercises(markup: str, expected_title: str) -> list[dict]:
    document = Document()
    document.feed(markup)
    title_node = document.root.first("title")
    title = title_node.text().partition(" | ")[2].strip() if title_node else ""
    if title and expected_title and title.casefold() != expected_title.strip().casefold():
        raise ValueError("The shared workout title does not match the Health Connect session.")

    exercises = []
    for heading in document.root.find_all("h5"):
        parent = heading.parent
        if not parent or not parent.parent:
            continue
        siblings = parent.parent.elements
        index = siblings.index(parent)
        if index + 1 >= len(siblings) or not siblings[index + 1].text(" ").startswith("SETS"):
            continue
        rows = []
        for row in siblings[2:]:
            label, paragraph = row.first("h5"), row.first("p")
            rows.append({
                "label": label.text() if label else "",
                "text": paragraph.text() if paragraph else "",
                "all": row.text(" "),
            })
        exercises.append({"name": heading.text(), "rows": rows})
    return exercises


def browser_from_archive(archive: Path) -> Path:
    directory = Path(tempfile.gettempdir()) / "vitalx-browser"
    marker = directory / ".ready"
    with _BROWSER_LOCK:
        if not marker.exists():
            directory.mkdir(parents=True, exist_ok=True)
            with tarfile.open(archive, "r:gz") as bundle:
                bundle.extractall(directory, filter="data")
            marker.touch()
    executable = next(directory.glob("chromium_headless_shell-*/**/chrome-headless-shell"), None)
    if not executable:
        raise RuntimeError("The hosted Chromium executable was not found.")
    return executable


def render_exercises(url: str, expected_title: str, executable: Path) -> list[dict]:
    with tempfile.TemporaryDirectory(prefix="vitalx-browser-profile-") as profile:
        command = [
            str(executable), "--dump-dom", "--virtual-time-budget=15000",
            f"--user-data-dir={profile}", url,
        ]
        options = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
        result = subprocess.run(command, capture_output=True, timeout=50, **options)
        if result.returncode:
            raise ValueError("The shared workout page could not be rendered.")
        markup = result.stdout.decode("utf-8", errors="replace")
        return extract_exercises(markup, expected_title)
