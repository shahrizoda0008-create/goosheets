from dataclasses import dataclass
from pathlib import Path
import os

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    bot_token: str
    spreadsheet_id: str
    worksheet_name: str
    credentials_path: Path
    google_credentials_json: str
    admin_ids: frozenset[int]
    openai_api_key: str
    openai_model: str


def _parse_admin_ids(raw: str) -> frozenset[int]:
    ids: set[int] = set()
    for part in raw.split(","):
        item = part.strip()
        if not item:
            continue
        if not item.isdigit():
            raise ValueError(f"ADMIN_IDS ichida noto'g'ri ID: {item!r}")
        ids.add(int(item))
    return frozenset(ids)


def load_config() -> Config:
    load_dotenv()

    bot_token = os.getenv("BOT_TOKEN", "").strip()
    if not bot_token:
        raise ValueError("BOT_TOKEN .env faylida ko'rsatilmagan.")

    spreadsheet_id = os.getenv("SPREADSHEET_ID", "").strip()
    if not spreadsheet_id:
        raise ValueError("SPREADSHEET_ID .env faylida ko'rsatilmagan.")

    worksheet_name = os.getenv("WORKSHEET_NAME", "Sheet1").strip() or "Sheet1"
    credentials_path = Path(
        os.getenv("GOOGLE_CREDENTIALS_PATH", "credentials.json").strip()
    )
    google_credentials_json = os.getenv("GOOGLE_CREDENTIALS_JSON", "").strip()
    admin_ids = _parse_admin_ids(os.getenv("ADMIN_IDS", ""))
    openai_api_key = os.getenv("OPENAI_API_KEY", "").strip()
    openai_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"

    return Config(
        bot_token=bot_token,
        spreadsheet_id=spreadsheet_id,
        worksheet_name=worksheet_name,
        credentials_path=credentials_path,
        google_credentials_json=google_credentials_json,
        admin_ids=admin_ids,
        openai_api_key=openai_api_key,
        openai_model=openai_model,
    )
