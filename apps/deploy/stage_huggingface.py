"""Build a data-free Hugging Face Space source directory."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "artifacts" / "vitalx-hf-space"


def copy_file(relative: Path | str) -> None:
    relative = Path(relative)
    target = OUTPUT / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / relative, target)


def main() -> None:
    if OUTPUT.exists():
        raise SystemExit(f"{OUTPUT} already exists. Choose a new output directory or move it first.")
    OUTPUT.mkdir(parents=True)
    for file in (ROOT / "apps/api/app").rglob("*.py"):
        if "__pycache__" not in file.parts:
            copy_file(file.relative_to(ROOT))
    for name in ("requirements.txt", "requirements-hevy-links.txt", "requirements-cloud.txt"):
        copy_file(Path("apps/api") / name)
    for name in (
        "package.json", "package-lock.json", "index.html", "vite.config.ts",
        "postcss.config.js", "tailwind.config.js",
    ):
        copy_file(Path("apps/web") / name)
    for file in (ROOT / "apps/web").glob("tsconfig*.json"):
        copy_file(file.relative_to(ROOT))
    for file in (ROOT / "apps/web/src").rglob("*"):
        if file.is_file() and file.suffix in {".ts", ".tsx", ".css"}:
            copy_file(file.relative_to(ROOT))
    copy_file(".dockerignore")
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    dockerfile = dockerfile.replace("    VITALX_DATABASE_URL=sqlite:////data/vitalx.db \\\n", "")
    dockerfile = "\n".join(line for line in dockerfile.splitlines() if not line.startswith("CMD "))
    command = (
        'if [ -z "$VITALX_DATABASE_URL" ]; then '
        'echo "A persistent database URL is required"; exit 1; fi; '
        'exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}'
    )
    (OUTPUT / "Dockerfile").write_text(
        dockerfile + "\nCMD " + json.dumps(["sh", "-c", command]) + "\n", encoding="utf-8"
    )
    (OUTPUT / "README.md").write_text(
        """---
title: VitalX
sdk: docker
app_port: 7860
---

# VitalX

This Space runs the VitalX dashboard and API. This package contains source code only.
It does not include local health records or environment files.

The Space needs a persistent database. Set `VITALX_DATABASE_URL` to a
SQLAlchemy PostgreSQL URL using the `postgresql+psycopg://` driver. The
container refuses to start without a database URL. Free Space hardware can
sleep, so continuous operation requires an appropriate hardware plan.

Use a private Space for personal data. Mobile and desktop access to a private
Space has not yet been validated.
""",
        encoding="utf-8",
    )
    print(f"Created {OUTPUT}")


if __name__ == "__main__":
    main()
