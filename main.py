import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from bot.config import load_config
from bot.handlers import common, records
from bot.services.ai_parser import AIRecordParser
from bot.services.sheets import GoogleSheetsService


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    )
    logger = logging.getLogger(__name__)

    config = load_config()
    sheets = GoogleSheetsService(
        credentials_path=config.credentials_path,
        spreadsheet_id=config.spreadsheet_id,
        worksheet_name=config.worksheet_name,
        credentials_json=config.google_credentials_json,
    )
    ai_parser = AIRecordParser(
        api_key=config.openai_api_key,
        model=config.openai_model,
    )

    logger.info("Google Sheets ga ulanmoqda...")
    await sheets.initialize()
    logger.info("Google Sheets ga muvaffaqiyatli ulandi.")
    logger.info("AI parser holati: %s", "yoqilgan" if ai_parser.enabled else "o'chiq")

    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    # Dependency injection: handlerlarga config, sheets va ai_parser avtomatik uzatiladi
    dp.workflow_data.update(config=config, sheets=sheets, ai_parser=ai_parser)

    dp.include_router(common.router)
    dp.include_router(records.router)

    await bot.delete_webhook(drop_pending_updates=True)
    logger.info("Bot ishga tushdi!")
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
