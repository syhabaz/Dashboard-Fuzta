import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
LINKS_PATH = BASE_DIR / "config" / "links.json"

with open(LINKS_PATH, "r", encoding="utf-8") as file:
    LINKS = json.load(file)