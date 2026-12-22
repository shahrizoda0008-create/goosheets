import json
import logging
import re
from dataclasses import dataclass

from openai import AsyncOpenAI

logger = logging.getLogger(__name__)

_PHONE_PATTERN = re.compile(
    r"(?:\+?998[\s\-()]*)?\d{2}[\s\-()]*\d{3}[\s\-()]*\d{2}[\s\-()]*\d{2}"
)
_GREETINGS = {
    "salom",
    "assalomu alaykum",
    "assalom",
    "privet",
    "hi",
    "hello",
    "rahmat",
    "raxmat",
    "ok",
    "test",
    "yaxshi",
}

SYSTEM_PROMPT = """Sen Telegram bot uchun yordamchisan. Foydalanuvchi erkin matn ko'rinishida (o'zbek, rus yoki ingliz tilida) Google Sheets jadvaliga qo'shish uchun ma'lumot yuboradi.

Jadval ustunlari:
- full_name: Ism va familiya (agar yozilmagan bo'lsa bo'sh qator "")
- phone: Telefon raqam (agar O'zbekiston raqami 9 ta raqam bilan yozilsa, +998 qo'shib yoz; agar umuman bo'lmasa bo'sh qator "")
- note: Qo'shimcha izoh, buyurtma, summa, sana yoki qolgan ma'lumot (agar bo'lmasa bo'sh qator "")

Qoidalar:
1. Agar xabar faqat salomlashish ("salom", "qalesan", "rahmat", "ok", "test") bo'lsa va jadvalga yozadigan ma'lumot bo'lmasa, `is_record: false` qaytar.
2. Agar xabarda ism, telefon, buyurtma, eslatma yoki jadvalga qo'shilishi mumkin bo'lgan biror ma'lumot bo'lsa, `is_record: true` qaytar.
3. Har doim FAQAT quyidagi JSON formatida javob ber:
{
  "is_record": true,
  "full_name": "...",
  "phone": "...",
  "note": "..."
}"""


@dataclass(frozen=True)
class ParsedRecord:
    is_record: bool
    full_name: str
    phone: str
    note: str
    used_fallback: bool = False


def _normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 9:
        return f"+998{digits}"
    if len(digits) == 12 and digits.startswith("998"):
        return f"+{digits}"
    return raw.strip()


def local_parse_record(text: str) -> ParsedRecord:
    """OpenAI ishlamaganda erkin matndan ism, telefon va izohni ajratib oluvchi parser."""
    cleaned = text.strip()
    if not cleaned:
        return ParsedRecord(False, "", "", "", used_fallback=True)

    if cleaned.lower().strip("!.?, ") in _GREETINGS:
        return ParsedRecord(False, "", "", "", used_fallback=True)

    phone = ""
    remaining = cleaned
    phone_match = _PHONE_PATTERN.search(cleaned)
    if phone_match:
        phone = _normalize_phone(phone_match.group(0))
        remaining = (
            cleaned[: phone_match.start()] + " " + cleaned[phone_match.end() :]
        )

    # Ortiqcha vergul, nuqta-vergul va bo'shliqlarni tozalash
    parts = [p.strip(" ,;-|") for p in re.split(r"[,;\n|]+", remaining) if p.strip(" ,;-|")]

    full_name = ""
    note = ""
    if len(parts) >= 2:
        full_name = parts[0]
        note = ", ".join(parts[1:])
    elif len(parts) == 1:
        single = parts[0]
        # Agar telefon topilgan bo'lsa va faqat harflardan iborat qisqa matn bo'lsa — ism
        if phone and re.fullmatch(r"[A-Za-zА-Яа-яЎўҚқҒғҲҳ'’`\-\s]{2,40}", single):
            full_name = single
        else:
            note = single

    return ParsedRecord(
        is_record=True,
        full_name=full_name,
        phone=phone,
        note=note or ("" if full_name or phone else cleaned),
        used_fallback=True,
    )


class AIRecordParser:
    """OpenAI orqali (xatolikda lokal fallback bilan) erkin matndan yozuv ajratadi."""

    def __init__(self, api_key: str, model: str = "gpt-4o-mini") -> None:
        self._client = AsyncOpenAI(api_key=api_key) if api_key else None
        self._model = model

    @property
    def enabled(self) -> bool:
        return True  # Lokal fallback har doim ishlaydi

    async def parse(self, text: str) -> ParsedRecord:
        if not self._client:
            return local_parse_record(text)

        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                temperature=0,
                timeout=10.0,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": text},
                ],
            )
            raw_content = (response.choices[0].message.content or "{}").strip()
            data = json.loads(raw_content)
            return ParsedRecord(
                is_record=bool(data.get("is_record", False)),
                full_name=str(data.get("full_name", "") or "").strip(),
                phone=str(data.get("phone", "") or "").strip(),
                note=str(data.get("note", "") or "").strip(),
            )
        except Exception as exc:
            logger.warning(
                "OpenAI ishlamadi (%s), lokal parser ishlatilmoqda.",
                type(exc).__name__,
            )
            return local_parse_record(text)
