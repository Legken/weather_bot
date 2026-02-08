from telegram import ReplyKeyboardMarkup, KeyboardButton, Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters
from .wardrobe import Wardrobe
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

def main_menu():
    keyboard = [
        [KeyboardButton("👕 Показать гардероб")],
        [KeyboardButton("➕ Добавить вещь"), KeyboardButton("🗑 Удалить вещь")],
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Выбери действие 👇",
        reply_markup=main_menu()
    )

async def handle_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    if update.message.text == "❌ Отмена":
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
            "Введите название вещи 👕",
            reply_markup=cancel_menu()
        )

    elif text == "🗑 Удалить вещь":
        context.user_data["state"] = REMOVE_ITEM
        await update.message.reply_text(
            "Введите название вещи для удаления 🗑",
            reply_markup=cancel_menu()
        )

async def handle_add_steps(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    if text == "❌ Отмена":
        context.user_data.clear()
        await update.message.reply_text(
            "Действие отменено 👍",
            reply_markup=main_menu()
        )
        return

    state = context.user_data.get("state")
    if state == ADD_NAME:
        context.user_data["item"]["name"] = text
        context.user_data["state"] = ADD_COLOR
        await update.message.reply_text("Цвет? 🎨")

    elif state == ADD_COLOR:
        context.user_data["item"]["color"] = text
        context.user_data["state"] = ADD_TYPE
        await update.message.reply_text("Тип (верх / низ / обувь)?")

    elif state == ADD_TYPE:
        context.user_data["item"]["type_"] = text
        context.user_data["state"] = ADD_MATERIAL
        await update.message.reply_text("Материал?")

    elif state == ADD_MATERIAL:
        context.user_data["item"]["material"] = text
        context.user_data["state"] = ADD_MIN_TEMP
        await update.message.reply_text("Минимальная температура (число)")

    elif state == ADD_MIN_TEMP:
        try:
            value = int(text)
        except ValueError:
            await update.message.reply_text("Введите целое число ❗ Например: -10")
            return

        context.user_data["item"]["min_temp"] = value
        context.user_data["state"] = ADD_MAX_TEMP
        await update.message.reply_text("Максимальная температура")

    elif state == ADD_MAX_TEMP:
        try:
            value = int(text)
        except ValueError:
            await update.message.reply_text("Введите целое число ❗ Например: 5")
            return

        context.user_data["item"]["max_temp"] = value
        context.user_data["state"] = ADD_WATERPROOF
        await update.message.reply_text("Непромокаемая? (да / нет) ☔")

    elif state == ADD_WATERPROOF:
        waterproof = text.lower() in ("да", "yes", "true")
        context.user_data["item"]["waterproof"] = waterproof

        item = context.user_data["item"]
        wardrobe.add_item(**item)

        context.user_data.clear()
        await update.message.reply_text("Вещь добавлена ✅", reply_markup=main_menu())
    elif state == REMOVE_ITEM:
        name = text
        removed = wardrobe.remove_item(name)

        context.user_data.clear()

        if removed:
            await update.message.reply_text(
                f"Вещь «{name}» удалена ✅",
                reply_markup=main_menu()
            )
        else:
            await update.message.reply_text(
                f"Вещь «{name}» не найдена 😢",
                reply_markup=main_menu()
            )

async def list_items(update: Update, context: ContextTypes.DEFAULT_TYPE):
    items = wardrobe.list_items()
    if not items:
        await update.message.reply_text("Гардероб пуст")
        return

    message = ""
    for item in items:
        wp = "Да" if item['waterproof'] else "Нет"
        message += (
            f"{item['name']} | {item['color']} | {item['type']} | "
            f"{item['material']} | {item['min_temp']}–{item['max_temp']}°C | "
            f"Непромокаемость: {wp}\n"
        )
    await update.message.reply_text(message)

def cancel_menu():
    keyboard = [
        [KeyboardButton("❌ Отмена")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_menu))
app.run_polling()