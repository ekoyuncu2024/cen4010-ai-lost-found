from dataclasses import dataclass
import os

@dataclass(frozen=True)
class Settings:
    database_path: str = os.getenv("LOSTFOUND_DB", "data/lostfound.db")
    rules_version: str = "rules-1.0"
    model_version: str = "local-tfidf-1.0"
    candidate_threshold: float = 0.28
    max_found_reports: int = 1000

SETTINGS = Settings()
