"""Run with the dedicated build environment's Python, on the target OS."""

import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    npm = shutil.which("npm.cmd" if sys.platform == "win32" else "npm")
    if not npm:
        raise SystemExit("Install Node.js (including npm) before building.")
    for command in ([npm, "ci"], [npm, "run", "build"]):
        subprocess.run(command, cwd=ROOT / "frontend", check=True)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--distpath",
            str(ROOT / "dist"),
            "--workpath",
            str(ROOT / "build"),
            str(ROOT / "packaging" / "ReChorder.spec"),
        ],
        cwd=ROOT,
        check=True,
    )
    bundle = ROOT / "dist" / "ReChorder"
    shutil.copy2(ROOT / "packaging" / "TESTER_README.txt", bundle / "READ_ME_FIRST.txt")
    notices = bundle / "licenses"
    notices.mkdir(exist_ok=True)
    shutil.copy2(ROOT / "LICENSE", notices / "ReChorder-MIT.txt")
    shutil.copy2(
        ROOT / "backend" / "rechorder" / "exporters" / "schemas" / "LICENSE",
        notices / "ProPresenter7-Proto-MIT.txt",
    )
    for name in ("react", "react-dom", "scheduler"):
        shutil.copy2(
            ROOT / "frontend" / "node_modules" / name / "LICENSE",
            notices / f"{name}.txt",
        )
    for package in (
        "@fontsource/alata",
        "@fontsource-variable/instrument-sans",
        "@fontsource-variable/red-hat-mono",
    ):
        shutil.copy2(
            ROOT / "frontend" / "node_modules" / package / "LICENSE",
            notices / f"{package.split('/')[-1]}-OFL.txt",
        )
    if sys.platform == "darwin":
        launcher = bundle / "Start ReChorder.command"
        launcher.write_text('#!/bin/sh\ncd -- "$(dirname -- "$0")"\nexec ./ReChorder\n')
        launcher.chmod(0o755)
    installed = subprocess.check_output(
        [sys.executable, "-m", "pip", "list", "--format=freeze", "--disable-pip-version-check"],
        text=True,
    )
    (bundle / "build-environment.txt").write_text(installed, encoding="utf-8")
    (bundle / "build-info.json").write_text(
        json.dumps(
            {
                "python": sys.version,
                "platform": platform.platform(),
                "architecture": platform.machine(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Built {bundle}. Test before distributing; keep the whole folder together.")


if __name__ == "__main__":
    main()
