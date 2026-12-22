import html
import logging
import re

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.config import Config
from bot.keyboards import (
    BTN_ADD,
    BTN_CANCEL,
    BTN_DELETE,
    BTN_LIST,
    BTN_SEARCH,
    BTN_SKIP,
    BTN_STATS,
    cancel_keyboard,
    confirm_keyboard,
    main_menu_keyboard,
    note_keyboard,
    phone_keyboard,
)
from bot.services.ai_parser import AIRecordParser
from bot.services.sheets import GoogleSheetsService, SheetRecord
from bot.states import AddRecordState, DeleteRecordState, SearchRecordState

logger = logging.getLogger(__name__)
router = Router()

PHONE_REGEX = re.compile(r"^\+?\d[\d\s\-()]{6,18}\d$")


def _is_admin(user_id: int | None, config: Config) -> bool:
    return bool(user_id is not None and user_id in config.admin_ids)


def _format_record(rec: SheetRecord) -> str:
    return (
        f"<b>#{rec.record_id}</b> | {html.escape(rec.created_at)}\n"
        f"👤 <b>Ism:</b> {html.escape(rec.full_name)}\n"
        f"📞 <b>Tel:</b> {html.escape(rec.phone)}\n"
        f"📝 <b>Izoh:</b> {html.escape(rec.note)}\n"
        f"🔗 <b>Telegram:</b> {html.escape(rec.username)}"
    )


def _split_long_message(text: str, max_len: int = 3800) -> list[str]:
    if len(text) <= max_len:
        return [text]
    chunks: list[str] = []
    current = ""
    for block in text.split("\n\n"):
        candidate = f"{current}\n\n{block}" if current else block
        if len(candidate) > max_len:
            if current:
                chunks.append(current)
            current = block
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks


# --- Yozuv qo'shish (FSM) ---


@router.message(F.text == BTN_ADD)
async def start_add_record(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(AddRecordState.full_name)
    await message.answer(
        "Ism va familiyangizni kiriting:",
        reply_markup=cancel_keyboard(),
    )


@router.message(AddRecordState.full_name)
async def process_full_name(message: Message, state: FSMContext) -> None:
    name = (message.text or "").strip()
    if len(name) < 2 or len(name) > 100:
        await message.answer("Iltimos, to'g'ri ism kiriting (2-100 belgi).")
        return
    await state.update_data(full_name=name)
    await state.set_state(AddRecordState.phone)
    await message.answer(
        "Telefon raqamingizni yuboring (masalan: <code>+998901234567</code>) "
        "yoki pastdagi tugmani bosing:",
        reply_markup=phone_keyboard(),
    )


@router.message(AddRecordState.phone, F.contact)
async def process_phone_contact(message: Message, state: FSMContext) -> None:
    phone = message.contact.phone_number if message.contact else ""
    if not phone.startswith("+"):
        phone = f"+{phone}"
    await state.update_data(phone=phone)
    await state.set_state(AddRecordState.note)
    await message.answer(
        "Qo'shimcha izoh kiriting (yoki o'tkazib yuboring):",
        reply_markup=note_keyboard(),
    )


@router.message(AddRecordState.phone)
async def process_phone_text(message: Message, state: FSMContext) -> None:
    phone = (message.text or "").strip()
    if not PHONE_REGEX.match(phone):
        await message.answer(
            "Telefon raqam formati noto'g'ri. Masalan: <code>+998901234567</code>"
        )
        return
    await state.update_data(phone=phone)
    await state.set_state(AddRecordState.note)
    await message.answer(
        "Qo'shimcha izoh kiriting (yoki o'tkazib yuboring):",
        reply_markup=note_keyboard(),
    )


@router.message(AddRecordState.note)
async def process_note(message: Message, state: FSMContext) -> None:
    raw = (message.text or "").strip()
    note = "" if raw == BTN_SKIP else raw
    if len(note) > 500:
        await message.answer("Izoh 500 belgidan oshmasligi kerak.")
        return
    await state.update_data(note=note)
    await state.set_state(AddRecordState.confirm)
    data = await state.get_data()
    preview = (
        "<b>Ma'lumotlarni tasdiqlaysizmi?</b>\n\n"
        f"👤 <b>Ism:</b> {html.escape(data['full_name'])}\n"
        f"📞 <b>Tel:</b> {html.escape(data['phone'])}\n"
        f"📝 <b>Izoh:</b> {html.escape(note or '-')}"
    )
    await message.answer(preview, reply_markup=confirm_keyboard())


@router.callback_query(AddRecordState.confirm, F.data == "record:cancel")
async def cancel_save(
    callback: CallbackQuery, state: FSMContext, config: Config
) -> None:
    await state.clear()
    await callback.answer("Bekor qilindi")
    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.message.answer(
            "Yozuv saqlanmadi.",
            reply_markup=main_menu_keyboard(
                is_admin=_is_admin(callback.from_user.id, config)
            ),
        )


@router.callback_query(AddRecordState.confirm, F.data == "record:save")
async def confirm_save(
    callback: CallbackQuery,
    state: FSMContext,
    sheets: GoogleSheetsService,
    config: Config,
) -> None:
    data = await state.get_data()
    await state.clear()
    await callback.answer("Saqlanmoqda...")

    user = callback.from_user
    try:
        record = await sheets.add_record(
            full_name=data["full_name"],
            phone=data["phone"],
            note=data.get("note", ""),
            user_id=user.id,
            username=user.username,
        )
    except Exception:
        logger.exception("Google Sheets ga yozishda xatolik")
        if callback.message:
            await callback.message.edit_reply_markup(reply_markup=None)
            await callback.message.answer(
                "Xatolik yuz berdi: ma'lumotni Google Sheets ga saqlab bo'lmadi. "
                "Iltimos, keyinroq urinib ko'ring.",
                reply_markup=main_menu_keyboard(is_admin=_is_admin(user.id, config)),
            )
        return

    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.message.answer(
            f"✅ Yozuv muvaffaqiyatli saqlandi!\n\n{_format_record(record)}",
            reply_markup=main_menu_keyboard(is_admin=_is_admin(user.id, config)),
        )


# --- Oxirgi yozuvlarni ko'rish ---


@router.message(F.text == BTN_LIST)
async def list_records(
    message: Message, sheets: GoogleSheetsService, config: Config
) -> None:
    try:
        records = await sheets.get_recent_records(limit=10)
    except Exception:
        logger.exception("Google Sheets dan o'qishda xatolik")
        await message.answer("Google Sheets dan ma'lumot olishda xatolik yuz berdi.")
        return

    if not records:
        await message.answer(
            "Jadvalda hozircha yozuvlar yo'q.",
            reply_markup=main_menu_keyboard(
                is_admin=_is_admin(
                    message.from_user.id if message.from_user else None, config
                )
            ),
        )
        return

    text = "<b>Oxirgi yozuvlar:</b>\n\n" + "\n\n".join(
        _format_record(r) for r in records
    )
    for chunk in _split_long_message(text):
        await message.answer(chunk)


# --- Qidirish ---


@router.message(F.text == BTN_SEARCH)
async def start_search(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(SearchRecordState.query)
    await message.answer(
        "Qidirish uchun ism, telefon raqam, izoh yoki ID kiriting:",
        reply_markup=cancel_keyboard(),
    )


@router.message(SearchRecordState.query)
async def process_search(
    message: Message,
    state: FSMContext,
    sheets: GoogleSheetsService,
    config: Config,
) -> None:
    query = (message.text or "").strip()
    if not query:
        await message.answer("Iltimos, qidiruv so'zini kiriting.")
        return
    await state.clear()
    is_admin = _is_admin(message.from_user.id if message.from_user else None, config)

    try:
        results = await sheets.search_records(query)
    except Exception:
        logger.exception("Qidirishda xatolik")
        await message.answer(
            "Qidirishda xatolik yuz berdi.",
            reply_markup=main_menu_keyboard(is_admin=is_admin),
        )
        return

    if not results:
        await message.answer(
            f"«{html.escape(query)}» bo'yicha hech narsa topilmadi.",
            reply_markup=main_menu_keyboard(is_admin=is_admin),
        )
        return

    text = f"<b>Topilgan natijalar ({len(results)}):</b>\n\n" + "\n\n".join(
        _format_record(r) for r in results
    )
    for idx, chunk in enumerate(_split_long_message(text)):
        await message.answer(
            chunk,
            reply_markup=main_menu_keyboard(is_admin=is_admin) if idx == 0 else None,
        )


# --- Statistika ---


@router.message(F.text == BTN_STATS)
async def show_stats(message: Message, sheets: GoogleSheetsService) -> None:
    try:
        stats = await sheets.get_stats()
    except Exception:
        logger.exception("Statistika olishda xatolik")
        await message.answer("Statistikani olishda xatolik yuz berdi.")
        return

    await message.answer(
        "📊 <b>Jadval statistikasi:</b>\n\n"
        f"• Jami yozuvlar: <b>{stats['total']}</b>\n"
        f"• Bugun qo'shilgan: <b>{stats['today']}</b>\n"
        f"• Foydalanuvchilar soni: <b>{stats['unique_users']}</b>"
    )


# --- O'chirish (faqat admin) ---


@router.message(F.text == BTN_DELETE)
async def start_delete(
    message: Message, state: FSMContext, config: Config
) -> None:
    user_id = message.from_user.id if message.from_user else None
    if not _is_admin(user_id, config):
        await message.answer("Bu amal faqat adminlar uchun ruxsat etilgan.")
        return
    await state.clear()
    await state.set_state(DeleteRecordState.record_id)
    await message.answer(
        "O'chirmoqchi bo'lgan yozuvning ID raqamini kiriting:",
        reply_markup=cancel_keyboard(),
    )


@router.message(DeleteRecordState.record_id)
async def process_delete(
    message: Message,
    state: FSMContext,
    sheets: GoogleSheetsService,
    config: Config,
) -> None:
    raw = (message.text or "").strip().lstrip("#")
    if not raw.isdigit():
        await message.answer("Iltimos, to'g'ri raqamli ID kiriting (masalan: 5).")
        return

    record_id = int(raw)
    await state.clear()
    is_admin = _is_admin(message.from_user.id if message.from_user else None, config)

    try:
        deleted = await sheets.delete_record(record_id)
    except Exception:
        logger.exception("Yozuvni o'chirishda xatolik")
        await message.answer(
            "O'chirishda xatolik yuz berdi.",
            reply_markup=main_menu_keyboard(is_admin=is_admin),
        )
        return

    if deleted:
        await message.answer(
            f"✅ <b>#{record_id}</b> raqamli yozuv o'chirildi.",
            reply_markup=main_menu_keyboard(is_admin=is_admin),
        )
    else:
        await message.answer(
            f"⚠️ <b>#{record_id}</b> raqamli yozuv topilmadi.",
            reply_markup=main_menu_keyboard(is_admin=is_admin),
        )


# --- Erkin matnni to'g'ridan-to'g'ri Google Sheets ga yozish ---

_MENU_TEXTS = {BTN_ADD, BTN_LIST, BTN_SEARCH, BTN_STATS, BTN_DELETE, BTN_CANCEL, BTN_SKIP}


@router.message(StateFilter(None), F.text, ~F.text.startswith("/"), ~F.text.in_(_MENU_TEXTS))
async def auto_add_from_text(
    message: Message,
    sheets: GoogleSheetsService,
    ai_parser: AIRecordParser,
    config: Config,
) -> None:
    text = (message.text or "").strip()
    if not text:
        return

    user = message.from_user
    is_admin = _is_admin(user.id if user else None, config)

    parsed = await ai_parser.parse(text)

    if not parsed.is_record or not (parsed.full_name or parsed.phone or parsed.note):
        await message.answer(
            "Jadvalga yozuv qo'shish uchun ma'lumot yuboring, masalan:\n"
            "• <code>Taxi 20000</code>\n"
            "• <code>Ali Valiyev, +998901234567, 2 ta buyurtma</code>",
            reply_markup=main_menu_keyboard(is_admin=is_admin),
        )
        return

    full_name = parsed.full_name or (user.full_name if user else "-")
    phone = parsed.phone or "-"
    note = parsed.note or text

    try:
        record = await sheets.add_record(
            full_name=full_name,
            phone=phone,
            note=note,
            user_id=user.id if user else 0,
            username=user.username if user else None,
        )
    except Exception:
        logger.exception("Google Sheets ga yozuvni saqlashda xatolik")
        await message.answer(
            "Google Sheets ga saqlashda xatolik yuz berdi. Keyinroq urinib ko'ring.",
            reply_markup=main_menu_keyboard(is_admin=is_admin),
        )
        return

    await message.answer(
        f"✅ Jadvalga to'g'ridan-to'g'ri saqlandi!\n\n{_format_record(record)}",
        reply_markup=main_menu_keyboard(is_admin=is_admin),
    )
