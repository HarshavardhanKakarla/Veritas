import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from seed_database import seed


def ensure_seeded():
    db_url = os.environ.get("DATABASE_URL", "sqlite:///./veritas.db")
    seed(db_url)

