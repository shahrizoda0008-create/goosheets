# Telegram + Google Sheets Bot

`aiogram 3` va `gspread` asosida yozilgan, Google Sheets bilan asinxron (non-blocking) ishlaydigan Telegram bot.

## Imkoniyatlari

- **Yozuv qo'shish** — bosqichma-bosqich forma (FSM): ism, telefon (kontakt tugmasi yoki matn), izoh va tasdiqlash
- **Oxirgi yozuvlar** — jadvaldagi oxirgi 10 ta yozuvni ko'rish
- **Qidirish** — ism, telefon, izoh, username yoki ID bo'yicha qidirish
- **Statistika** — jami yozuvlar, bugungi yozuvlar va noyob foydalanuvchilar soni
- **O'chirish** — faqat `ADMIN_IDS` da ko'rsatilgan adminlar uchun ID bo'yicha yozuvni o'chirish
- **Avtomatik sarlavha** — jadval bo'sh bo'lsa `ID, Sana, Ism, Telefon, Izoh, Telegram User ID, Username` ustunlarini o'zi yaratadi

## Loyiha tuzilmasi

```text
tg_sheets_bot/
├── bot/
│   ├── config.py           # .env sozlamalari
│   ├── keyboards.py        # Reply va Inline klaviaturalar
│   ├── states.py           # FSM holatlari
│   ├── handlers/
│   │   ├── common.py       # /start, /help, /cancel
│   │   └── records.py      # CRUD, qidirish va statistika
│   └── services/
│       └── sheets.py       # Google Sheets servisi (asyncio.to_thread bilan)
├── main.py                 # Kirish nuqtasi
├── requirements.txt
├── .env.example
└── README.md
```

## O'rnatish va sozlash

### 1. Virtual muhit va kutubxonalar

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Google Cloud sozlash (`credentials.json`)

1. [Google Cloud Console](https://console.cloud.google.com/) ga kiring va yangi loyiha yarating.
2. **APIs & Services → Library** bo'limidan quyidagi API larni yoqing:
   - **Google Sheets API**
   - **Google Drive API**
3. **APIs & Services → Credentials → Create Credentials → Service Account** orqali servis akkaunt yarating.
4. Yaratilgan servis akkauntga kirib, **Keys → Add Key → Create new key → JSON** ni tanlab faylni yuklab oling.
5. Fayl nomini `credentials.json` deb o'zgartiring va loyiha papkasiga joylashtiring.

### 3. Google Sheets ga ruxsat berish

1. Yangi Google Sheet yarating.
2. URL manzildan **SPREADSHEET_ID** ni oling:
   `https://docs.google.com/spreadsheets/d/SPREADSHEET_ID/edit`
3. `credentials.json` ichidagi `client_email` manzilini nusxalang.
4. Google Sheet da **Share** tugmasini bosib, o'sha email ga **Editor** huquqi bering.

### 4. `.env` faylini sozlash

`.env.example` dan `.env` nusxa oling va qiymatlarni to'ldiring:

```env
BOT_TOKEN=123456:ABC-DEF...
SPREADSHEET_ID=your_google_spreadsheet_id_here
WORKSHEET_NAME=Sheet1
GOOGLE_CREDENTIALS_PATH=credentials.json
ADMIN_IDS=123456789
```

### 5. Botni ishga tushirish

```powershell
python main.py
```

## Eslatma

`credentials.json` va `.env` fayllarini hech qachon GitHub ga yuklamang — ular `.gitignore` ga qo'shilgan.
