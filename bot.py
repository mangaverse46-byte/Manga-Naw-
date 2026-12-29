import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from app.config import config
from app.api import api
from app.handlers import router

async def main() -> None:
    if not config.bot_token:
        raise RuntimeError('BOT_TOKEN is missing. Copy .env.example to .env and set your token.')
    logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(levelname)s | %(name)s | %(message)s')
    bot=Bot(token=config.bot_token,default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp=Dispatcher()
    dp.include_router(router)
    try:
        await api.start()
        me=await bot.get_me()
        logging.info('Manga Naw started as @%s',me.username)
        await dp.start_polling(bot, close_bot_session=False, tasks_concurrency_limit=20, tasks_shutdown_timeout=20)
    finally:
        await api.close()
        await bot.session.close()

if __name__=='__main__':
    asyncio.run(main())
