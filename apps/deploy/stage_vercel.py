"""Create a data-free Vercel source package for local verification."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "artifacts" / "vitalx-vercel"


def copy(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def main() -> None:
    if OUTPUT.exists():
        raise SystemExit(f"{OUTPUT} already exists. Move it before rebuilding.")
    OUTPUT.mkdir(parents=True)
    api = ROOT / "apps/api/app"
    for file in api.rglob("*.py"):
        if "__pycache__" not in file.parts:
            copy(file, OUTPUT / "app" / file.relative_to(api))

    web = ROOT / "apps/web"
    for name in (
        "package.json", "package-lock.json", "index.html", "vite.config.ts",
        "postcss.config.js", "tailwind.config.js",
    ):
        copy(web / name, OUTPUT / "frontend" / name)
    for file in web.glob("tsconfig*.json"):
        copy(file, OUTPUT / "frontend" / file.name)
    for file in (web / "src").rglob("*"):
        if file.is_file() and file.suffix in {".ts", ".tsx", ".css"}:
            copy(file, OUTPUT / "frontend/src" / file.relative_to(web / "src"))

    requirements = (ROOT / "apps/api/requirements.txt").read_text(encoding="utf-8")
    (OUTPUT / "requirements.txt").write_text(
        requirements.rstrip() + "\npsycopg[binary]>=3.2,<4\n",
        encoding="utf-8",
    )
    (OUTPUT / "main.py").write_text(
        '''import os
from pathlib import Path

root = Path(__file__).resolve().parent
os.environ.setdefault("VITALX_SERVERLESS", "1")
os.environ.setdefault("VITALX_WEB_DIR", str(root / "web"))
archive = root / ".browser" / "chromium.tar.gz"
if archive.is_file():
    os.environ.setdefault("VITALX_BROWSER_ARCHIVE", str(archive))

from app.main import app
''',
        encoding="utf-8",
    )
    (OUTPUT / "build.sh").write_text(
        """#!/usr/bin/env bash
set -euo pipefail
npm --prefix frontend ci
npm --prefix frontend run build -- --outDir ../web --emptyOutDir
python3 -m venv /tmp/vitalx-browser-build
/tmp/vitalx-browser-build/bin/pip install playwright==1.66.1
PLAYWRIGHT_BROWSERS_PATH=/tmp/vitalx-playwright-cache /tmp/vitalx-browser-build/bin/python -m playwright install chromium --only-shell
python3 - <<'PY'
from pathlib import Path
import tarfile

cache = Path("/tmp/vitalx-playwright-cache")
shell = next(cache.glob("chromium_headless_shell-*"))
for locale in shell.glob("**/locales/*.pak"):
    if locale.name != "en-US.pak":
        locale.unlink()
Path(".browser").mkdir(exist_ok=True)
with tarfile.open(".browser/chromium.tar.gz", "w:gz", compresslevel=6) as bundle:
    bundle.add(shell, arcname=shell.name)
PY
""",
        encoding="utf-8",
        newline="\n",
    )
    (OUTPUT / "vercel.json").write_text(
        json.dumps({
            "framework": "fastapi",
            "regions": ["sin1"],
            "buildCommand": "bash build.sh",
            "functions": {
                "main.py": {
                    "includeFiles": "{web/**,.browser/**}",
                    "excludeFiles": "frontend/**",
                }
            },
        }, indent=2) + "\n",
        encoding="utf-8",
    )
    (OUTPUT / ".vercelignore").write_text(
        ".env*\n.neon\n.vercel\nfrontend/node_modules\n", encoding="utf-8", newline="\n"
    )
    (OUTPUT / "README.md").write_text(
        """# VitalX Vercel prototype

This package contains source code only. It excludes the local database and
environment files. The application requires a persistent PostgreSQL database
through `VITALX_DATABASE_URL`, using the `postgresql+psycopg://` driver.

The serverless mode runs Hevy link imports during a mobile sync request.
Independent scheduled cloud sync is not yet implemented. Mobile background
sync remains controlled by Android. The Chromium build and its runtime
dependencies still need to be verified on Vercel.

Private access from the mobile and desktop apps has not been validated.
Do not upload personal health records until that is resolved.
""",
        encoding="utf-8",
    )
    print(f"Created {OUTPUT}")


if __name__ == "__main__":
    main()
