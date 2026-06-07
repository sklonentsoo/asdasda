import asyncio
import logging
import os
import re
from datetime import datetime
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from dotenv import load_dotenv

# Импортируем наши OSINT модули
from osint_modules import search_username, search_email, search_phone

# Загрузка переменных окружения
load_dotenv()

# Конфигурация
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не найден в переменных окружения")

# ID администратора (можно указать несколько через запятую)
ADMIN_IDS = [int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip()]
if not ADMIN_IDS:
    print("⚠️ ВНИМАНИЕ: ADMIN_IDS не задан! Админ-панель будет недоступна.")

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Инициализация бота
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Статистика использования (простая, в памяти)
stats = {
    "total_queries": 0,
    "queries_by_type": {"username": 0, "email": 0, "phone": 0},
    "users": set(),
    "user_queries": {},
    "start_time": datetime.now()
}

# ========== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ==========

def is_admin(user_id: int) -> bool:
    """Проверяет, является ли пользователь администратором"""
    return user_id in ADMIN_IDS

def detect_query_type(query: str) -> str:
    """Определяет тип запроса: username, email или phone"""
    query = query.strip()
    
    if "@" in query and "." in query:
        return "email"
    
    phone_pattern = re.compile(r'^[\+]?[0-9\s\-\(\)]{7,20}$')
    if phone_pattern.match(query):
        return "phone"
    
    return "username"

def update_stats(user_id: int, query_type: str):
    """Обновляет статистику использования"""
    stats["total_queries"] += 1
    stats["queries_by_type"][query_type] += 1
    stats["users"].add(user_id)
    
    if user_id not in stats["user_queries"]:
        stats["user_queries"][user_id] = 0
    stats["user_queries"][user_id] += 1

# ========== КОМАНДА /start ==========
@dp.message(Command("start"))
async def cmd_start(message: Message):
    user_name = message.from_user.first_name or "пользователь"
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔍 Поиск", callback_data="help_search")],
        [InlineKeyboardButton(text="ℹ️ Инфо", callback_data="help_info"), 
         InlineKeyboardButton(text="📊 Статистика", callback_data="help_stats")],
        [InlineKeyboardButton(text="❓ Помощь", callback_data="help_commands")]
    ])
    
    await message.answer(
        f"👋 Привет, {user_name}!\n\n"
        f"Я **OSINT-бот** для поиска по открытым источникам.\n\n"
        f"🔹 Отправь мне username, email или телефон\n"
        f"🔹 Используй команду `/search`\n"
        f"🔹 Или просто напиши данные для поиска\n\n"
        f"Нажми на кнопки ниже, чтобы узнать больше:",
        parse_mode="Markdown",
        reply_markup=keyboard
    )

# ========== КОМАНДА /help ==========
@dp.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "📚 **Справка по командам**\n\n"
        "**Основные команды:**\n"
        "`/start` - Приветствие и главное меню\n"
        "`/help` - Эта справка\n"
        "`/search <данные>` - Поиск по username/email/телефону\n"
        "`/info` - Информация о боте\n"
        "`/stats` - Статистика использования (для всех)\n"
        "`/donate` - Поддержать проект\n\n"
        "**Примеры поиска:**\n"
        "`/search johndoe` - поиск по логину\n"
        "`/search user@example.com` - поиск по email\n"
        "`/search +79261234567` - поиск по телефону\n\n"
        "**Админ-команды:** (только для администраторов)\n"
        "`/admin` - Админ-панель\n"
        "`/broadcast <текст>` - Рассылка всем пользователям\n"
        "`/get_users` - Список уникальных пользователей\n"
        "`/stats_full` - Полная статистика\n"
        "`/reset_stats` - Сбросить статистику\n\n"
        "⚡ Все данные из **открытых публичных источников**",
        parse_mode="Markdown",
        disable_web_page_preview=True
    )

# ========== КОМАНДА /search ==========
@dp.message(Command("search"))
async def cmd_search(message: Message):
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.answer(
            "❌ **Ошибка:** Укажите данные для поиска.\n\n"
            "Примеры:\n"
            "`/search johndoe`\n"
            "`/search user@example.com`\n"
            "`/search +79261234567`",
            parse_mode="Markdown"
        )
        return
    
    query = args[1].strip()
    query_type = detect_query_type(query)
    user_id = message.from_user.id
    
    # Обновляем статистику
    update_stats(user_id, query_type)
    
    status_msg = await message.answer(
        f"🔍 **Поиск** `{query}`...\n"
        f"📂 Тип: {query_type}\n"
        f"⏳ Пожалуйста, подождите (5-15 секунд)...",
        parse_mode="Markdown"
    )
    
    try:
        if query_type == "username":
            results = await search_username(query)
            await send_username_results(message, query, results, status_msg)
            
        elif query_type == "email":
            results = await search_email(query)
            await send_email_results(message, query, results, status_msg)
            
        else:
            results = await search_phone(query)
            await send_phone_results(message, query, results, status_msg)
            
    except Exception as e:
        logger.error(f"Ошибка при поиске: {e}")
        await status_msg.edit_text(
            f"❌ **Ошибка при выполнении поиска**\n"
            f"```\n{str(e)[:200]}\n```",
            parse_mode="Markdown"
        )

# ========== КОМАНДА /info ==========
@dp.message(Command("info"))
async def cmd_info(message: Message):
    uptime = datetime.now() - stats["start_time"]
    hours = uptime.seconds // 3600
    minutes = (uptime.seconds % 3600) // 60
    
    await message.answer(
        "🤖 **Информация о боте**\n\n"
        f"**Название:** OSINT Search Bot\n"
        f"**Версия:** 2.0\n"
        f"**Разработчик:** @your_username\n"
        f"**Язык:** Python + aiogram\n"
        f"**Работает:** {uptime.days}д {hours}ч {minutes}м\n\n"
        f"**Возможности:**\n"
        f"• Поиск по username (12+ платформ)\n"
        f"• Проверка email (Gravatar + утечки)\n"
        f"• Информация по номеру телефона\n\n"
        f"📊 Всего запросов: {stats['total_queries']}\n"
        f"👥 Уникальных пользователей: {len(stats['users'])}\n\n"
        f"_Данные только из открытых источников_",
        parse_mode="Markdown"
    )

# ========== КОМАНДА /stats (публичная статистика) ==========
@dp.message(Command("stats"))
async def cmd_stats(message: Message):
    await message.answer(
        "📊 **Публичная статистика**\n\n"
        f"🔹 Всего запросов: `{stats['total_queries']}`\n"
        f"🔹 Уникальных пользователей: `{len(stats['users'])}`\n\n"
        f"**По типам запросов:**\n"
        f"• Username: `{stats['queries_by_type']['username']}`\n"
        f"• Email: `{stats['queries_by_type']['email']}`\n"
        f"• Телефон: `{stats['queries_by_type']['phone']}`\n\n"
        f"🕐 Бот активен с {stats['start_time'].strftime('%d.%m.%Y %H:%M')}",
        parse_mode="Markdown"
    )

# ========== КОМАНДА /donate ==========
@dp.message(Command("donate"))
async def cmd_donate(message: Message):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 Поддержать проект", callback_data="donate_info")]
    ])
    
    await message.answer(
        "💖 **Поддержать разработку**\n\n"
        "Если вам полезен этот бот, вы можете поддержать его развитие:\n\n"
        "**Криптовалюта:**\n"
        "`USDT (TRC20): TXXXXXXXXXXXXXXXXXXXXXXXXXXXX`\n"
        "`BTC: 1XXXXXXXXXXXXXXXXXXXXXXXXXXXXXX`\n\n"
        "**Другие способы:**\n"
        "Напишите @your_username для деталей\n\n"
        "Спасибо за поддержку! 🙏",
        parse_mode="Markdown",
        reply_markup=keyboard
    )

# ========== КОМАНДА /search_history ==========
@dp.message(Command("history"))
async def cmd_history(message: Message):
    user_id = message.from_user.id
    user_queries = stats["user_queries"].get(user_id, 0)
    
    await message.answer(
        f"📜 **Ваша активность**\n\n"
        f"Вы сделали `{user_queries}` запросов.\n\n"
        f"_История конкретных запросов не сохраняется для приватности._",
        parse_mode="Markdown"
    )

# ========== АДМИН-КОМАНДЫ ==========

# Проверка прав для админ-команд
async def admin_only(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ **Доступ запрещен.** Эта команда только для администраторов.", parse_mode="Markdown")
        return False
    return True

@dp.message(Command("admin"))
async def cmd_admin(message: Message):
    if not await admin_only(message):
        return
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Полная статистика", callback_data="admin_stats")],
        [InlineKeyboardButton(text="👥 Список пользователей", callback_data="admin_users")],
        [InlineKeyboardButton(text="📢 Сделать рассылку", callback_data="admin_broadcast")],
        [InlineKeyboardButton(text="🔄 Сбросить статистику", callback_data="admin_reset")],
        [InlineKeyboardButton(text="📋 Инфо о сервере", callback_data="admin_info")]
    ])
    
    await message.answer(
        "🔐 **Админ-панель**\n\n"
        f"**Статистика сейчас:**\n"
        f"• Запросов: {stats['total_queries']}\n"
        f"• Пользователей: {len(stats['users'])}\n"
        f"• Время работы: {datetime.now() - stats['start_time']}\n\n"
        f"Выберите действие:",
        parse_mode="Markdown",
        reply_markup=keyboard
    )

@dp.message(Command("stats_full"))
async def cmd_stats_full(message: Message):
    if not await admin_only(message):
        return
    
    uptime = datetime.now() - stats["start_time"]
    
    await message.answer(
        "📈 **Полная статистика**\n\n"
        f"**Общая:**\n"
        f"• Всего запросов: {stats['total_queries']}\n"
        f"• Уникальных пользователей: {len(stats['users'])}\n"
        f"• Username-запросов: {stats['queries_by_type']['username']}\n"
        f"• Email-запросов: {stats['queries_by_type']['email']}\n"
        f"• Phone-запросов: {stats['queries_by_type']['phone']}\n\n"
        f"**Система:**\n"
        f"• Время работы: {uptime.days}д {uptime.seconds//3600}ч {(uptime.seconds%3600)//60}м\n"
        f"• Запущен: {stats['start_time'].strftime('%d.%m.%Y %H:%M:%S')}\n\n"
        f"**Топ пользователей:**\n{await get_top_users()}",
        parse_mode="Markdown"
    )

async def get_top_users(limit: int = 5) -> str:
    """Возвращает топ пользователей по запросам"""
    sorted_users = sorted(stats["user_queries"].items(), key=lambda x: x[1], reverse=True)[:limit]
    if not sorted_users:
        return "Нет данных"
    
    result = []
    for i, (user_id, count) in enumerate(sorted_users, 1):
        try:
            user = await bot.get_chat(user_id)
            name = user.first_name or str(user_id)
        except:
            name = str(user_id)
        result.append(f"{i}. {name[:20]} — {count} запросов")
    
    return "\n".join(result)

@dp.message(Command("get_users"))
async def cmd_get_users(message: Message):
    if not await admin_only(message):
        return
    
    users_list = list(stats["users"])
    if not users_list:
        await message.answer("📭 Список пользователей пуст.")
        return
    
    # Ограничиваем вывод 50 пользователями, чтобы не превысить лимит Telegram
    user_text = "\n".join([f"• `{uid}`" for uid in users_list[:50]])
    total = len(users_list)
    
    await message.answer(
        f"👥 **Список пользователей**\n\n"
        f"Всего: {total}\n"
        f"Последние 50:\n{user_text}\n\n"
        f"ID можно использовать для @ в рассылке",
        parse_mode="Markdown"
    )

@dp.message(Command("broadcast"))
async def cmd_broadcast(message: Message):
    if not await admin_only(message):
        return
    
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.answer(
            "📢 **Рассылка:**\n\n"
            "Использование: `/broadcast <текст сообщения>`\n\n"
            "Пример: `/broadcast Всем привет! Обновление бота.`",
            parse_mode="Markdown"
        )
        return
    
    broadcast_text = args[1]
    sent_count = 0
    fail_count = 0
    
    status_msg = await message.answer(f"📢 Начинаю рассылку {len(stats['users'])} пользователям...")
    
    for user_id in stats["users"]:
        try:
            await bot.send_message(user_id, f"📢 **Рассылка от администрации**\n\n{broadcast_text}", parse_mode="Markdown")
            sent_count += 1
            await asyncio.sleep(0.05)  # Небольшая задержка, чтобы не заблокировали
        except Exception as e:
            fail_count += 1
            logger.error(f"Не удалось отправить {user_id}: {e}")
    
    await status_msg.edit_text(
        f"✅ **Рассылка завершена**\n\n"
        f"📨 Отправлено: {sent_count}\n"
        f"❌ Ошибок: {fail_count}\n"
        f"👥 Всего пользователей: {len(stats['users'])}"
    )

@dp.message(Command("reset_stats"))
async def cmd_reset_stats(message: Message):
    if not await admin_only(message):
        return
    
    global stats
    stats = {
        "total_queries": 0,
        "queries_by_type": {"username": 0, "email": 0, "phone": 0},
        "users": set(),
        "user_queries": {},
        "start_time": datetime.now()
    }
    
    await message.answer("🔄 **Статистика сброшена!** Все счетчики обнулены.")

@dp.message(Command("shutdown"))
async def cmd_shutdown(message: Message):
    if not await admin_only(message):
        return
    
    await message.answer("🛑 **Бот останавливается...**")
    logger.warning("Бот остановлен администратором")
    await bot.session.close()
    exit(0)

# ========== CALLBACK HANDLERS ==========

@dp.callback_query(lambda c: c.data.startswith("help_"))
async def handle_help_callbacks(callback: CallbackQuery):
    action = callback.data.replace("help_", "")
    
    if action == "search":
        text = "🔍 **Как пользоваться поиском**\n\nПросто напиши команду `/search` и данные через пробел.\n\nПримеры:\n`/search johndoe`\n`/search mail@example.com`\n`/search +79261234567`\n\nИли просто отправь данные в чат — бот сам определит тип."
    elif action == "info":
        text = "ℹ️ **О боте**\n\nБот ищет информацию только в **открытых источниках** (соцсети, публичные API, Gravatar, etc.)\n\nНикаких взломанных баз данных!\n\nКод бота написан на Python с использованием aiogram."
    elif action == "stats":
        text = f"📊 **Быстрая статистика**\n\nВсего запросов: {stats['total_queries']}\nПользователей: {len(stats['users'])}\nUsername: {stats['queries_by_type']['username']}\nEmail: {stats['queries_by_type']['email']}\nТелефон: {stats['queries_by_type']['phone']}"
    elif action == "commands":
        text = "❓ **Все команды**\n\n/start — Главное меню\n/help — Справка\n/search — Поиск данных\n/info — О боте\n/stats — Статистика\n/history — Ваша активность\n/donate — Поддержка"
    else:
        text = "Выберите пункт меню"
    
    await callback.message.edit_text(text, parse_mode="Markdown")
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("admin_"))
async def handle_admin_callbacks(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return
    
    action = callback.data.replace("admin_", "")
    
    if action == "stats":
        await cmd_stats_full(callback.message)
    elif action == "users":
        await cmd_get_users(callback.message)
    elif action == "broadcast":
        await callback.message.answer("📢 Отправьте текст рассылки командой:\n`/broadcast <текст>`", parse_mode="Markdown")
    elif action == "reset":
        await cmd_reset_stats(callback.message)
    elif action == "info":
        text = "🖥 **Информация о сервере**\n\n"
        text += f"Python версия: {os.sys.version[:50]}\n"
        text += f"Бот запущен: {stats['start_time'].strftime('%Y-%m-%d %H:%M:%S')}\n"
        text += f"Память: {stats['total_queries'] * 0.001:.2f} KB (приблизительно)"
        await callback.message.answer(text)
    
    await callback.answer()

@dp.callback_query(lambda c: c.data == "donate_info")
async def handle_donate_callback(callback: CallbackQuery):
    await callback.message.answer(
        "💖 **Способы поддержки**\n\n"
        "USDT (TRC20): `TXXXXXXXXXXXXXXXXXXXXXXXXXXXX`\n"
        "BTC: `1XXXXXXXXXXXXXXXXXXXXXXXXXXXXXX`\n\n"
        "Или напишите @your_username",
        parse_mode="Markdown"
    )
    await callback.answer()

# ========== ОБРАБОТКА ТЕКСТОВЫХ СООБЩЕНИЙ ==========
@dp.message(F.text & ~F.text.startswith('/'))
async def handle_text(message: Message):
    query = message.text.strip()
    if len(query) > 3:
        update_stats(message.from_user.id, detect_query_type(query))
        # Создаем команду /search и обрабатываем
        fake_message = types.Message(
            message_id=message.message_id,
            from_user=message.from_user,
            chat=message.chat,
            date=message.date,
            text=f"/search {query}"
        )
        await cmd_search(fake_message)
    else:
        await message.answer(
            "❓ Слишком короткий запрос.\n\n"
            "Используйте `/search <данные>` или отправьте более длинный текст.",
            parse_mode="Markdown"
        )

# ========== ОТПРАВКА РЕЗУЛЬТАТОВ ==========

async def send_username_results(message: Message, query: str, results: list, status_msg: Message):
    if not results:
        await status_msg.edit_text(
            f"📭 **По запросу** `{query}` **ничего не найдено**\n\n"
            f"Пользователь не зарегистрирован на проверенных платформах.",
            parse_mode="Markdown"
        )
        return
    
    text = f"✅ **Найдено профилей:** {len(results)}\n\n"
    for profile in results[:20]:
        text += f"• [{profile['name']}]({profile['url']})\n"
    
    if len(results) > 20:
        text += f"\n*и еще {len(results) - 20} профилей...*"
    
    await status_msg.edit_text(text, parse_mode="Markdown", disable_web_page_preview=True)

async def send_email_results(message: Message, query: str, results: dict, status_msg: Message):
    text = f"📧 **Результаты для email:** `{query}`\n\n"
    
    if results.get("gravatar_exists"):
        text += "🖼 **Gravatar:** Зарегистрирован\n"
    else:
        text += "🖼 **Gravatar:** Не зарегистрирован\n"
    
    breaches = results.get("breaches", [])
    if breaches:
        text += f"\n⚠️ **Найден в утечках:** {len(breaches)}\n"
        for breach in breaches[:5]:
            text += f"   • {breach}\n"
    else:
        text += "\n✅ **В публичных утечках не найден**\n"
    
    text += "\n_Данные основаны на публичных источниках._"
    await status_msg.edit_text(text, parse_mode="Markdown")

async def send_phone_results(message: Message, query: str, results: dict, status_msg: Message):
    if not results.get("valid"):
        await status_msg.edit_text(
            f"📞 **Номер** `{query}` **недействителен**\n\n"
            f"Проверьте правильность формата.",
            parse_mode="Markdown"
        )
        return
    
    text = f"📞 **Результаты для номера:** `{query}`\n\n"
    text += f"✅ **Валидный номер**\n"
    text += f"🌍 **Страна:** {results.get('country', 'Не определена')}\n"
    text += f"📱 **Оператор:** {results.get('carrier', 'Не определён')}\n"
    
    if results.get("timezone"):
        text += f"🕒 **Часовой пояс:** {results.get('timezone')}\n"
    
    if results.get("formatted"):
        text += f"🔢 **Форматированный:** `{results.get('formatted')}`\n"
    
    text += f"\n_Информация основана на открытых данных операторов связи._"
    await status_msg.edit_text(text, parse_mode="Markdown")

# ========== ЗАПУСК ==========
async def main():
    logger.info("🚀 OSINT-бот запущен!")
    logger.info(f"👥 Администраторы: {ADMIN_IDS if ADMIN_IDS else 'НЕ ЗАДАНЫ'}")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())