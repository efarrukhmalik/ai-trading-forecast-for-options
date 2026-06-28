from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main() -> None:
    """Launch the native Windows Forms app.

    The visible desktop app is implemented in ``run_app.ps1`` so it does not
    depend on Python's Tcl/Tk runtime. The analytics backend remains Python.
    """

    app_root = Path(__file__).resolve().parents[3]
    script = app_root / "run_app.ps1"
    if sys.platform != "win32":
        raise SystemExit("The desktop form is Windows-only. Use scripts/run_analysis_cli.py for CLI analysis.")
    if not script.exists():
        raise SystemExit(f"Launcher not found: {script}")
    subprocess.run(
        [
            "powershell.exe",
            "-STA",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script),
        ],
        cwd=str(app_root),
        check=False,
    )
