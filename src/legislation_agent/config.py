import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

try:
    ANTHROPIC_API_KEY = os.environ["ANTHROPIC_API_KEY"]
except KeyError:
    raise RuntimeError(
        "ANTHROPIC_API_KEY not set. Copy .env.example to .env and add your key."
    )

try:
    CONGRESS_API_KEY = os.environ["CONGRESS_API_KEY"]
except KeyError:
    raise RuntimeError(
        "CONGRESS_API_KEY not set. Get a free key at https://api.congress.gov/sign-up/"
    )

GOVINFO_API_KEY = os.environ.get("GOVINFO_API_KEY", "DEMO_KEY")

DATA_DIR = Path(
    os.environ.get("LEGIS_DATA_DIR", Path.home() / ".legislation_agent")
).expanduser()
KB_DIR = DATA_DIR / "knowledge_base"
CACHE_DIR = DATA_DIR / "cache"

for _d in [DATA_DIR, KB_DIR, CACHE_DIR]:
    _d.mkdir(parents=True, exist_ok=True)

CONGRESS_BASE_URL = "https://api.congress.gov/v3"
GOVINFO_BASE_URL = "https://api.govinfo.gov"

CURRENT_CONGRESS = 119

MODEL = "claude-opus-4-7"

BILL_TYPE_MAP = {
    "HR": "hr",
    "S": "s",
    "HJRES": "hjres",
    "SJRES": "sjres",
    "HCONRES": "hconres",
    "SCONRES": "sconres",
    "HRES": "hres",
    "SRES": "sres",
}
