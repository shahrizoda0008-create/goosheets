from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.config import Config
from bot.keyboards import BTN_CANCEL, main_menu_keyboard

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, config: Config) -> None:
    await state.clear()
    is_admin = bool(message.from_user and message.from_user.id in config.admin_ids)
    text = (
        f"Assalomu alaykum, {message.from_user.full_name if message.from_user else 'do\'st'}!\n\n"
        "Men Google Sheets bilan ishlaydigan Telegram botman.\n"
        "Quyidagi tugmalar orqali ma'lumot qo'shishingiz, ko'rishingiz va qidirishingiz mumkin."
    )
    await message.answer(text, reply_markup=main_menu_keyboard(is_admin=is_admin))


@router.message(Command("help"))
async def cmd_help(message: Message, config: Config) -> None:
    is_admin = bool(message.from_user and message.from_user.id in config.admin_ids)
    lines = [
        "<b>Buyruqlar va imkoniyatlar:</b>",
        "• /start — Asosiy menyuni ochish",
        "• /help — Yordam",
        "• /cancel — Joriy amalni bekor qilish",
        "• <b>Yozuv qo'shish</b> — Google Sheets ga yangi qator qo'shadi",
        "• <b>Oxirgi yozuvlar</b> — Oxirgi 10 ta yozuvni ko'rsatadi",
        "• <b>Qidirish</b> — Ism, telefon, izoh yoki ID bo'yicha qidiradi",
        "• <b>Statistika</b> — Jami va bugungi yozuvlar soni",
    ]
    if is_admin:
        lines.append("• <b>O'chirish</b> — ID bo'yicha yozuvni o'chirish (admin)")
    await message.answer(
        "\n".join(lines),
        reply_markup=main_menu_keyboard(is_admin=is_admin),
    )


@router.message(Command("cancel"))
@router.message(F.text == BTN_CANCEL)
async def cmd_cancel(message: Message, state: FSMContext, config: Config) -> None:
    is_admin = bool(message.from_user and message.from_user.id in config.admin_ids)
    current_state = await state.get_state()
    if current_state is None:
        await message.answer(
            "Bekor qilinadigan faol amal yo'q.",
            reply_markup=main_menu_keyboard(is_admin=is_admin),
        )
        return
    await state.clear()
    await message.answer(
        "Amal bekor qilindi.",
        reply_markup=main_menu_keyboard(is_admin=is_admin),
    )
