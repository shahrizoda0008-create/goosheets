import asyncio
from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
from typing import Any

from google.oauth2.service_account import Credentials
import gspread
from gspread.exceptions import WorksheetNotFound

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

HEADERS = [
    "ID",
    "Sana",
    "Ism",
    "Telefon",
    "Izoh",
    "Telegram User ID",
    "Username",
]


@dataclass(frozen=True)
class SheetRecord:
    record_id: int
    created_at: str
    full_name: str
    phone: str
    note: str
    user_id: str
    username: str

    @classmethod
    def from_row(cls, row: list[Any]) -> "SheetRecord":
        padded = [str(cell).strip() for cell in row] + [""] * max(0, 7 - len(row))
        try:
            rec_id = int(padded[0])
        except ValueError:
            rec_id = 0
        return cls(
            record_id=rec_id,
            created_at=padded[1],
            full_name=padded[2],
            phone=padded[3],
            note=padded[4],
            user_id=padded[5],
            username=padded[6],
        )


class GoogleSheetsService:
    """Google Sheets bilan xavfsiz (non-blocking) ishlash servisi."""

    def __init__(
        self,
        credentials_path: Path,
        spreadsheet_id: str,
        worksheet_name: str = "Sheet1",
        credentials_json: str = "",
    ) -> None:
        self._credentials_path = credentials_path
        self._credentials_json = credentials_json
        self._spreadsheet_id = spreadsheet_id
        self._worksheet_name = worksheet_name
        self._worksheet: gspread.Worksheet | None = None
        self._lock = asyncio.Lock()

    def _connect_sync(self) -> gspread.Worksheet:
        if self._credentials_json:
            info = json.loads(self._credentials_json)
            creds = Credentials.from_service_account_info(info, scopes=SCOPES)
        else:
            if not self._credentials_path.exists():
                raise FileNotFoundError(
                    f"Google credentials fayli topilmadi: {self._credentials_path}"
                )
            creds = Credentials.from_service_account_file(
                str(self._credentials_path),
                scopes=SCOPES,
            )
        client = gspread.authorize(creds)
        spreadsheet = client.open_by_key(self._spreadsheet_id)
        try:
            worksheet = spreadsheet.worksheet(self._worksheet_name)
        except WorksheetNotFound:
            worksheet = spreadsheet.add_worksheet(
                title=self._worksheet_name,
                rows=1000,
                cols=len(HEADERS),
            )
        self._ensure_headers_sync(worksheet)
        return worksheet

    @staticmethod
    def _ensure_headers_sync(worksheet: gspread.Worksheet) -> None:
        first_row = worksheet.row_values(1)
        if not first_row:
            worksheet.update(range_name="A1:G1", values=[HEADERS])

    def _get_worksheet_sync(self) -> gspread.Worksheet:
        if self._worksheet is None:
            self._worksheet = self._connect_sync()
        return self._worksheet

    async def initialize(self) -> None:
        """Ulanishni tekshirish va sarlavha qatorini tayyorlash."""
        async with self._lock:
            self._worksheet = await asyncio.to_thread(self._connect_sync)

    def _append_record_sync(
        self,
        full_name: str,
        phone: str,
        note: str,
        user_id: int,
        username: str,
    ) -> SheetRecord:
        ws = self._get_worksheet_sync()
        rows = ws.get_all_values()
        max_id = 0
        for row in rows[1:]:
            if row and row[0].strip().isdigit():
                max_id = max(max_id, int(row[0].strip()))

        new_id = max_id + 1
        next_row = len(rows) + 1
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        clean_username = f"@{username}" if username else "-"
        new_row = [
            new_id,
            created_at,
            full_name,
            phone,
            note or "-",
            str(user_id),
            clean_username,
        ]
        ws.update(
            range_name=f"A{next_row}:G{next_row}",
            values=[new_row],
            value_input_option="USER_ENTERED",
        )
        return SheetRecord.from_row(new_row)

    async def add_record(
        self,
        full_name: str,
        phone: str,
        note: str,
        user_id: int,
        username: str | None,
    ) -> SheetRecord:
        async with self._lock:
            return await asyncio.to_thread(
                self._append_record_sync,
                full_name,
                phone,
                note,
                user_id,
                username or "",
            )

    def _get_all_records_sync(self) -> list[SheetRecord]:
        ws = self._get_worksheet_sync()
        rows = ws.get_all_values()
        return [
            SheetRecord.from_row(row)
            for row in rows[1:]
            if any(cell.strip() for cell in row)
        ]

    async def get_recent_records(self, limit: int = 10) -> list[SheetRecord]:
        records = await asyncio.to_thread(self._get_all_records_sync)
        return records[-limit:][::-1]

    async def search_records(self, query: str, limit: int = 15) -> list[SheetRecord]:
        needle = query.strip().lower()
        records = await asyncio.to_thread(self._get_all_records_sync)
        matches = [
            rec
            for rec in records
            if needle in rec.full_name.lower()
            or needle in rec.phone.lower()
            or needle in rec.note.lower()
            or needle in rec.username.lower()
            or needle == str(rec.record_id)
        ]
        return matches[-limit:][::-1]

    def _delete_by_id_sync(self, record_id: int) -> bool:
        ws = self._get_worksheet_sync()
        id_column = ws.col_values(1)
        target = str(record_id)
        for row_index in range(2, len(id_column) + 1):
            if id_column[row_index - 1].strip() == target:
                ws.delete_rows(row_index)
                return True
        return False

    async def delete_record(self, record_id: int) -> bool:
        async with self._lock:
            return await asyncio.to_thread(self._delete_by_id_sync, record_id)

    async def get_stats(self) -> dict[str, int]:
        records = await asyncio.to_thread(self._get_all_records_sync)
        today_prefix = datetime.now().strftime("%Y-%m-%d")
        today_count = sum(
            1 for rec in records if rec.created_at.startswith(today_prefix)
        )
        unique_users = len({rec.user_id for rec in records if rec.user_id})
        return {
            "total": len(records),
            "today": today_count,
            "unique_users": unique_users,
        }
