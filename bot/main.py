from telegram import ReplyKeyboardMarkup, KeyboardButton, Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters, CallbackQueryHandler
from wardrobe import Wardrobe
import os
from dotenv import load_dotenv

ADD_NAME = "ADD_NAME"
ADD_COLOR = "ADD_COLOR"
ADD_TYPE = "ADD_TYPE"
ADD_MATERIAL = "ADD_MATERIAL"
ADD_MIN_TEMP = "ADD_MIN_TEMP"
ADD_MAX_TEMP = "ADD_MAX_TEMP"
ADD_WATERPROOF = "ADD_WATERPROOF"
REMOVE_ITEM = "REMOVE_ITEM"

load_dotenv()
TOKEN = os.getenv("TELEGRAM_TOKEN")

wardrobe = Wardrobe()

ITEMS_PER_PAGE = 5

def main_menu():
    keyboard = [
        [KeyboardButton("👕 Показать гардероб")],
        [KeyboardButton("➕ Добавить вещь"), KeyboardButton("🗑 Удалить вещь")],
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def cancel_menu():
    keyboard = [
        [KeyboardButton("❌ Отмена")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Это твой гардероб-бот 👕\nВыбери действие ниже ↓",
        reply_markup=main_menu()
    )

async def handle_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()

    if text == "❌ Отмена":
        context.user_data.clear()
        await update.message.reply_text(
            "Действие отменено 👍",
            reply_markup=main_menu()
        )
        return

    if context.user_data.get("state"):
        await handle_add_steps(update, context)
        return

    if text == "👕 Показать гардероб":
        await list_items(update, context)

    elif text == "➕ Добавить вещь":
        context.user_data["state"] = ADD_NAME
        context.user_data["item"] = {}
        await update.message.reply_text(
            "Как называется вещь? 👕",
            reply_markup=cancel_menu()
        )

    elif text == "🗑 Удалить вещь":
        context.user_data["state"] = REMOVE_ITEM
        await update.message.reply_text(
            "Введи название вещи, которую хочешь удалить 🗑\n(регистр не важен)",
            reply_markup=cancel_menu()
        )

    else:
        await update.message.reply_text(
            "Выбери действие из меню ↓",
            reply_markup=main_menu()
        )

async def handle_add_steps(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    state = context.user_data.get("state")
    item = context.user_data.setdefault("item", {})

    if text == "❌ Отмена":
        context.user_data.clear()
        await update.message.reply_text("Действие отменено 👍", reply_markup=main_menu())
        return

    if state == ADD_NAME:
        item["name"] = text
        context.user_data["state"] = ADD_COLOR
        await update.message.reply_text("Какой цвет? 🎨", reply_markup=cancel_menu())

    elif state == ADD_COLOR:
        item["color"] = text
        context.user_data["state"] = ADD_TYPE
        await update.message.reply_text("Тип вещи? (верх / низ / обувь / аксессуар / ...)", reply_markup=cancel_menu())

    elif state == ADD_TYPE:
        item["type_"] = text
        context.user_data["state"] = ADD_MATERIAL
        await update.message.reply_text("Из какого материала?", reply_markup=cancel_menu())

    elif state == ADD_MATERIAL:
        item["material"] = text
        context.user_data["state"] = ADD_MIN_TEMP
        await update.message.reply_text("Минимальная комфортная температура (°C)?\n(можно отрицательное число)", reply_markup=cancel_menu())

    elif state == ADD_MIN_TEMP:
        try:
            value = int(text)
            item["min_temp"] = value
            context.user_data["state"] = ADD_MAX_TEMP
            await update.message.reply_text("Максимальная комфортная температура (°C)?", reply_markup=cancel_menu())
        except ValueError:
            await update.message.reply_text("Нужно ввести целое число, например: -5, 0, 18", reply_markup=cancel_menu())
            return

    elif state == ADD_MAX_TEMP:
        try:
            value = int(text)
            min_t = item.get("min_temp")
            if min_t is not None and value < min_t:
                await update.message.reply_text(
                    f"Макс температура ({value}) ниже минимальной ({min_t}) — это странно 😅\nПопробуй ещё раз:",
                    reply_markup=cancel_menu()
                )
                return
            item["max_temp"] = value
            context.user_data["state"] = ADD_WATERPROOF
            keyboard = [["Да", "Нет"]]
            await update.message.reply_text(
                "Вещь непромокаемая?",
                reply_markup=ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)
            )
        except ValueError:
            await update.message.reply_text("Нужно ввести целое число, например: 5, 20, 30", reply_markup=cancel_menu())
            return

    elif state == ADD_WATERPROOF:
        text_lower = text.lower().strip()
        text_clean = ''.join(c for c in text_lower if c.isalnum() or c in '+-')
        waterproof = text_clean.startswith('да') or text_clean in ("yes", "y", "true", "+", "1")
        
        success_item = wardrobe.add_item(
            name=item["name"],
            color=item["color"],
            type_=item["type_"],
            material=item["material"],
            min_temp=item["min_temp"],
            max_temp=item["max_temp"],
            waterproof=waterproof
        )
        context.user_data.clear()

        if success_item:
            await update.message.reply_text(
                f"Вещь «{item['name']}» добавлена успешно ✅",
                reply_markup=main_menu()
            )
        else:
            await update.message.reply_text("Не удалось добавить вещь 😕", reply_markup=main_menu())

    elif state == REMOVE_ITEM:
        removed = wardrobe.remove_item(text)
        context.user_data.clear()
        if removed:
            await update.message.reply_text(
                f"Вещь «{removed['name']}» удалена 🗑️",
                reply_markup=main_menu()
            )
        else:
            await update.message.reply_text(
                f"Вещь «{text}» не найдена 😕",
                reply_markup=main_menu()
            )

def get_wardrobe_page(items, page: int = 0):
    total = len(items)
    if total == 0:
        return "Гардероб пуст 🫙", None

    start = page * ITEMS_PER_PAGE
    end = start + ITEMS_PER_PAGE
    page_items = items[start:end]

    lines = []
    for i, it in enumerate(page_items, start + 1):
        wp = "☔ да" if it["waterproof"] else "нет"
        temp = f"{it['min_temp']} … {it['max_temp']} °C"
        line = f"{i}. {it['name']}  ·  {it['color']}  ·  {it['type']}  ·  {temp}  ·  {wp}"
        lines.append(line)

    text = f"Твой гардероб (страница {page + 1} из {max(1, (total + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE)}):\n\n"
    text += "\n".join(lines)

    keyboard = []
    row = []

    if page > 0:
        row.append(InlineKeyboardButton("← Предыдущая", callback_data=f"page_{page-1}"))

    if end < total:
        row.append(InlineKeyboardButton("Следующая →", callback_data=f"page_{page+1}"))

    if row:
        keyboard.append(row)

    reply_markup = InlineKeyboardMarkup(keyboard) if keyboard else None

    return text, reply_markup

async def list_items(update: Update, context: ContextTypes.DEFAULT_TYPE):
    items = wardrobe.list_items()
    if not items:
        await update.message.reply_text("Гардероб пуст 🫙", reply_markup=main_menu())
        return

    context.user_data["page"] = 0
    context.user_data["wardrobe_items"] = items

    text, reply_markup = get_wardrobe_page(items, 0)

    await update.message.reply_text(
        text,
        reply_markup=reply_markup or main_menu()
    )

async def pagination_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if not query.data.startswith("page_"):
        return

    try:
        new_page = int(query.data.split("_")[1])
    except (IndexError, ValueError):
        await query.edit_message_text("Ошибка пагинации 😕")
        return

    items = context.user_data.get("wardrobe_items", [])
    if not items:
        await query.edit_message_text("Список устарел, обнови гардероб /start")
        return

    total_pages = max(1, (len(items) + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE)
    if new_page < 0 or new_page >= total_pages:
        await query.answer("Страница недоступна", show_alert=True)
        return

    context.user_data["page"] = new_page

    text, reply_markup = get_wardrobe_page(items, new_page)

    await query.edit_message_text(
        text,
        reply_markup=reply_markup or main_menu()
    )

def main():
    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_menu))
    app.add_handler(CallbackQueryHandler(pagination_handler))

    print("Бот запущен...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()