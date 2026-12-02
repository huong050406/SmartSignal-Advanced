import sys
import runpy
from pathlib import Path

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))

app_file = root / "apps" / "smart_radar_app.py"

if not app_file.is_file():
    raise FileNotFoundError(f"Không tìm thấy ứng dụng: {app_file}")

runpy.run_path(str(app_file), run_name="__main__")
