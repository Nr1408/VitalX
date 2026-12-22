"""Generate the VitalX launcher artwork and Android resources without dependencies."""

from pathlib import Path
import math
import struct
import zlib

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
RES = ROOT / "android/app/src/main/res"
MARK = [
    ([(29, 35), (40, 35), (53, 62), (66, 35), (78, 35), (56, 77), (49, 77)], (34, 229, 139)),
    ([(58, 39), (66, 39), (79, 61), (75, 69)], (56, 189, 248)),
]
START = (7, 18, 31)
END = (19, 64, 71)


def write_png(path, width, height, pixels):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)

    rows = b"".join(b"\0" + pixels[y * width * 4:(y + 1) * width * 4] for y in range(height))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def render(size, background, crop=False, mask=None):
    pixels = bytearray(size * size * 4)
    for y in range(size):
        for x in range(size):
            i = (y * size + x) * 4
            if background:
                t = (x + size - 1 - y) / (2 * max(1, size - 1))
                pixels[i:i + 4] = bytes((*[round(a + (b - a) * t) for a, b in zip(START, END)], 255))
    low, span = (13, 82) if crop else (0, 108)
    for points, color in MARK:
        scaled = [((x - low) * size / span, (y - low) * size / span) for x, y in points]
        for y in range(size):
            scan = y + 0.5
            crossings = []
            for (x1, y1), (x2, y2) in zip(scaled, scaled[1:] + scaled[:1]):
                if min(y1, y2) <= scan < max(y1, y2):
                    crossings.append(x1 + (scan - y1) * (x2 - x1) / (y2 - y1))
            crossings.sort()
            for left, right in zip(crossings[::2], crossings[1::2]):
                x1, x2 = max(0, math.ceil(left - 0.5)), min(size, math.ceil(right - 0.5))
                if x2 > x1:
                    i = (y * size + x1) * 4
                    pixels[i:i + (x2 - x1) * 4] = bytes((*color, 255)) * (x2 - x1)
    if mask:
        radius = size / 2 if mask == "round" else size * 0.22
        for y in range(size):
            for x in range(size):
                dx = max(radius - (x + 0.5), 0, (x + 0.5) - (size - radius))
                dy = max(radius - (y + 0.5), 0, (y + 0.5) - (size - radius))
                if dx * dx + dy * dy > radius * radius:
                    i = (y * size + x) * 4
                    pixels[i:i + 4] = b"\0\0\0\0"
    return pixels


def path_data(points):
    return "M" + " L".join(f"{x},{y}" for x, y in points) + " Z"


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    svg_paths = "\n".join(f'<path fill="#{r:02x}{g:02x}{b:02x}" d="{path_data(p)}"/>'
                          for p, (r, g, b) in MARK)
    (ASSETS / "vitalx-mark.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 108 108">\n' + svg_paths + '\n</svg>\n',
        encoding="utf-8")
    write_png(ASSETS / "vitalx-icon.png", 1024, 1024, render(1024, True))
    write_png(ASSETS / "vitalx-foreground.png", 1024, 1024, render(1024, False))
    background = bytearray()
    for y in range(1024):
        for x in range(1024):
            t = (x + 1023 - y) / 2046
            background.extend((*[round(a + (b - a) * t) for a, b in zip(START, END)], 255))
    write_png(ASSETS / "vitalx-background.png", 1024, 1024, background)
    paths = "\n".join(f'  <path android:fillColor="#{r:02X}{g:02X}{b:02X}" android:pathData="{path_data(p)}" />'
                      for p, (r, g, b) in MARK)
    drawable = RES / "drawable"
    drawable.mkdir(parents=True, exist_ok=True)
    (drawable / "vitalx_foreground.xml").write_text(
        '<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="108dp" '
        'android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">\n' + paths + '\n</vector>\n', encoding="utf-8")
    (drawable / "vitalx_background.xml").write_text(
        '<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">\n'
        '  <gradient android:angle="45" android:startColor="#07121F" android:endColor="#134047" />\n</shape>\n', encoding="utf-8")
    adaptive = RES / "mipmap-anydpi-v26"
    adaptive.mkdir(parents=True, exist_ok=True)
    for name in ("vitalx_launcher", "vitalx_launcher_round"):
        (adaptive / f"{name}.xml").write_text(
            '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
            '  <background android:drawable="@drawable/vitalx_background" />\n'
            '  <foreground android:drawable="@drawable/vitalx_foreground" />\n</adaptive-icon>\n', encoding="utf-8")
    for density, size in (("mdpi", 48), ("hdpi", 72), ("xhdpi", 96), ("xxhdpi", 144), ("xxxhdpi", 192)):
        for name, mask in (("vitalx_launcher", "square"), ("vitalx_launcher_round", "round")):
            write_png(RES / f"mipmap-{density}" / f"{name}.png", size, size, render(size, True, crop=True, mask=mask))


if __name__ == "__main__":
    main()
