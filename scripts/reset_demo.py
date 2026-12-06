from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import SETTINGS

p = ROOT / SETTINGS.database_path if not Path(SETTINGS.database_path).is_absolute() else Path(SETTINGS.database_path)
if p.exists():
    p.unlink()
print(f"reset {p}")
