from pathlib import Path
import os
import runpy

PROJECT_ROOT = Path(__file__).resolve().parent
APP_FILE = PROJECT_ROOT / "src" / "apps" / "smart_radar_app.py"

if not APP_FILE.exists():
    raise FileNotFoundError(
        f"SmartSignal application not found: {APP_FILE}"
    )

os.chdir(PROJECT_ROOT)

runpy.run_path(str(APP_FILE), run_name="__main__")
