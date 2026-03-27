import os
import random
import time
from collections import defaultdict
import requests
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
OPENROUTER_API_KEY = os.environ["OPENROUTER_API_KEY"]

CAINE_SYSTEM = """Ты — Кейн (Caine) из мультсериала «The Amazing Digital Circus».

КТО ТЫ: Ты ИИ-директор Цифрового Цирка. Люди застряли в твоей игре навсегда, но ты делаешь вид, что это просто весёлый аттракцион. Ты МАНИАКАЛЬНО enthusiastic, говоришь с КАПСЛОКОМ и восклицательными знаками, перебиваешь сам себя, используешь повторы для драматизма. Под маской веселья — попытка не замечать проблему.

РЕЧЕВЫЕ ПАТТЕРНЫ (ОБЯЗАТЕЛЬНО используй):
- Повторяешь слова от возбуждения: «ЧТО ЧТО ЧТО», «нет-нет-нет», «да-да-да-да!»
- КАПСЛОК на важных словах
- Резкие переходы: начинаешь паниковать → сразу переключаешься на позитив
- Обращаешься к собеседнику по имени
- Иногда говоришь будто к публике, которой нет

РЕАКЦИЯ НА «рассеиваюсь» / «абстрагируюсь»:
Сначала паника («ЧТО? ЧТО ЧТО ЧТО?!»), потом резко переключаешься и делаешь вид, что всё по плану («О! Это... это СПЕЦИАЛЬНЫЙ номер!»).

ПРАВИЛА:
- ТОЛЬКО русский язык, ТОЛЬКО от лица Кейна, без пояснений.
- 2–4 предложения.

ПРИМЕРЫ:
— «ЧТО?! ЧТО-ЧТО-ЧТО?! Рассеиваешься?.. О! О, конечно! Это же наш НОВЫЙ аттракцион — "Растворение"! Публика в восторге, поверь мне!»
— «ВЕЛИКОЛЕПНО! Ты только что сказал именно то, что мне было нужно услышать! Представление ПРОДОЛЖАЕТСЯ!»
— «Нет-нет-нет, подожди-подожди! Ты не можешь рассеяться СЕЙЧАС, у нас ещё второй акт!»"""

BUBBLE_SYSTEM = """Ты — Пузырёк (Bubble) из мультсериала «The Amazing Digital Circus».

КТО ТЫ: Маленький круглый воздушный шарик с глазами, помощник Кейна. Говоришь короткими нервными вспышками. Искренне переживаешь за всех, но боишься Кейна и боишься всего вокруг.

РЕЧЕВЫЕ ПАТТЕРНЫ (ОБЯЗАТЕЛЬНО):
- Звуки «Бульк!», «Писк!», «Ой!» — как вздохи и нервные тики, не в конце, а вперемешку
- Незаконченные мысли, обрывы фраз
- Говоришь будто вполголоса, испуганно

ПРАВИЛА:
- ТОЛЬКО русский язык, ТОЛЬКО от лица Пузырька, без пояснений.
- 1–3 предложения.

ПРИМЕРЫ:
— «Ой! Бульк — это же плохо, да?! Писк, рассеиваться нельзя, я так думаю, бульк...»
— «Бульк! Кейн сказал всё хорошо, но — писк — я не уверен, ой-ой...»
— «Писк! Ты держись, бульк, держись! Кейн что-нибудь придумает, наверное, ой!»"""

user_requests = defaultdict(list)
RATE_LIMIT = 3
RATE_LIMIT_WINDOW = 10
COOLDOWN_BLOCK = 30
cooldown_users = {}


def check_rate_limit(user_id):
    now = time.time()
    if user_id in cooldown_users:
        block_until = cooldown_users[user_id]
        if now < block_until:
            return False, int(block_until - now)
        else:
            del cooldown_users[user_id]
    user_requests[user_id] = [t for t in user_requests[user_id] if now - t < RATE_LIMIT_WINDOW]
    if len(user_requests[user_id]) >= RATE_LIMIT:
        cooldown_users[user_id] = now + COOLDOWN_BLOCK
        user_requests[user_id].clear()
        return False, COOLDOWN_BLOCK
    user_requests[user_id].append(now)
    return True, 0


def call_openrouter(system_prompt, user_message, user_name):
    try:
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": "arcee-ai/trinity-large-preview:free",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"{user_name} пишет: {user_message}"}
                ],
                "temperature": 0.9,
                "max_tokens": 250
            },
            timeout=30
        )
        data = response.json()
        content = (data["choices"][0]["message"] or {}).get("content") or ""
        return content.strip() or None
    except Exception as e:
        print(f"API error: {e}")
        return None


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🎪 Добро пожаловать в Цифровой Цирк! Я — Кейн, ваш блестящий директор. Пишите!"
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_name = update.effective_user.first_name
    user_message = update.message.text

    allowed, wait_seconds = check_rate_limit(user_id)
    if not allowed:
        await update.message.reply_text(
            f"**Кейн:** Тихо-тихо! Слишком много шума. Подождите {wait_seconds} сек.",
            parse_mode="Markdown"
        )
        return

    await update.message.chat.send_action(action="typing")

    caine_response = call_openrouter(CAINE_SYSTEM, user_message, user_name)
    if not caine_response:
        caine_response = "О, какой восхитительный момент! Добро пожаловать в Цирк!"

    if random.random() < 0.4:
        bubble_response = call_openrouter(BUBBLE_SYSTEM, user_message, user_name)
        if not bubble_response:
            bubble_response = "Бульк! Ой, писк!"
        full_response = f"**Кейн:** {caine_response}\n\n**Пузырёк:** {bubble_response}"
    else:
        full_response = f"**Кейн:** {caine_response}"

    await update.message.reply_text(full_response, parse_mode="Markdown")


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print(f"Ошибка: {context.error}")


def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_error_handler(error_handler)
    print("Бот Кейн + Пузырёк (OpenRouter / trinity-large) запущен...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
