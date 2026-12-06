from pathlib import Path
from app.config import SETTINGS
p=Path(SETTINGS.database_path)
if p.exists(): p.unlink()
print(f"reset {p}")
