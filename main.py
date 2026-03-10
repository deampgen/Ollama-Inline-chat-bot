import asyncio
import logging
import sys
import os
import time
import uuid
import aiohttp
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, InlineQuery, InlineQueryResultArticle, InputTextMessageContent

TOKEN = "ВАШ_НОВЫЙ_ТОКЕН"
OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "llama3.2:1b"
AI_TIMEOUT = 20

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(asctime)s - %(levelname)s - %(message)s")

dp = Dispatcher()
bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))

async def get_ai_answer(prompt: str) -> str:
    async with aiohttp.ClientSession() as session:
        async with session.post(
            OLLAMA_URL,
            json={
                "model": MODEL_NAME,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "num_predict": 500
                }
            },
            timeout=aiohttp.ClientTimeout(total=AI_TIMEOUT)
        ) as response:
            if response.status == 200:
                data = await response.json()
                return data['message']['content']
            else:
                raise Exception(f"Ollama error: {response.status}")

@dp.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        "🤖 <b>AI Inline Bot (Ollama)</b>\n\n"
        "💡 <b>Inline:</b> <code>@ваш_бот вопрос</code>\n"
        "💬 <b>Лично:</b> <code>/ask вопрос</code>",
        parse_mode=ParseMode.HTML
    )

@dp.message(Command("ask"))
async def cmd_ask(message: Message):
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.answer("❌ Пример: <code>/ask Что такое Python?</code>", parse_mode=ParseMode.HTML)
        return

    prompt = args[1]
    await bot.send_chat_action(message.chat.id, "typing")
    
    try:
        answer = await get_ai_answer(prompt)
        await message.answer(answer)
    except Exception as e:
        logging.error(f"/ask error: {e}")
        await message.answer(f"⚠️ Ошибка: {str(e)[:200]}")

@dp.inline_query()
async def inline_handler(query: InlineQuery):
    user_text = query.query.strip()
    start_time = time.time()
    
    if not user_text:
        await query.answer(
            results=[
                InlineQueryResultArticle(
                    id="help",
                    title="💡 Напишите вопрос",
                    description="Пример: Что такое Python?",
                    input_message_content=InputTextMessageContent(
                        message_text="🤖 <b>AI Bot</b>\n\nВведите: @бот ваш_вопрос",
                        parse_mode=ParseMode.HTML
                    )
                )
            ],
            cache_time=300,
            is_personal=True
        )
        return

    try:
        answer = await get_ai_answer(user_text)
        
        elapsed = time.time() - start_time
        if elapsed > 28:
            logging.warning(f"Query too slow ({elapsed:.1f}s), skipping")
            return
        
        if len(answer) > 4000:
            answer = answer[:3900] + "\n\n_(продолжение в /ask)_"
        
        await query.answer(
            results=[
                InlineQueryResultArticle(
                    id=str(uuid.uuid4()),
                    title=f"🤖 {user_text[:50]}{'...' if len(user_text) > 50 else ''}",
                    description="Нажмите для отправки",
                    input_message_content=InputTextMessageContent(
                        message_text=answer,
                        parse_mode=ParseMode.HTML
                    )
                )
            ],
            cache_time=0,
            is_personal=True
        )
        logging.info(f"✅ Inline OK за {time.time() - start_time:.1f}s")

    except asyncio.TimeoutError:
        logging.warning(f"⏱️ Timeout: '{user_text[:30]}...'")
    except Exception as e:
        logging.error(f"Inline error: {e}")
        if time.time() - start_time < 28:
            try:
                await query.answer(
                    results=[
                        InlineQueryResultArticle(
                            id="error",
                            title="❌ Ошибка",
                            description="Не удалось получить ответ",
                            input_message_content=InputTextMessageContent(
                                message_text=f"⚠️ Ошибка AI\n\nИспользуйте /ask",
                                parse_mode=ParseMode.HTML
                            )
                        )
                    ],
                    cache_time=0,
                    is_personal=True
                )
            except:
                pass

async def main():
    logging.info("🚀 Запуск бота...")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("🛑 Остановка бота")
