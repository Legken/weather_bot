from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
from .wardrobe import Wardrobe
import os
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("TELEGRAM_TOKEN")

wardrobe = Wardrobe()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Команды знаешь")

async def list_items(update: Update, context: ContextTypes.DEFAULT_TYPE):
    items = wardrobe.list_items()
    if not items:
        await update.message.reply_text("Гардероб пуст")
        return
    
    message = ""
    for item in items:
        message += (
            f"{item['name']} | {item['color']} | {item['type']} | "
            f"{item['material']} | {item['min_temp']}–{item['max_temp']}°C | "
            f"Непромокаемость: {item['waterproof']}\n"
        )
    await update.message.reply_text(message)

async def add_item(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        name, color, type_, material, min_temp, max_temp, waterproof = context.args
        min_temp = int(min_temp)
        max_temp = int(max_temp)
        waterproof = waterproof.lower() == "true"

        wardrobe.add_item(name, color, type_, material, min_temp, max_temp, waterproof)
        await update.message.reply_text(f"{name} добавлена в гардероб ✅")
    except ValueError:
        await update.message.reply_text("Неверные аргументы! Пример:\n/add Куртка Синий верх синтетика 5 15 True")
    except Exception as e:
        await update.message.reply_text(f"Ошибка: {e}")

async def remove_item(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        if not context.args:
            await update.message.reply_text("Укажи название вещи! Пример:\n/remove Куртка")
            return

        name = " ".join(context.args)
        removed = wardrobe.remove_item(name)

        if removed:
            await update.message.reply_text(f"{name} удалена из гардероба ✅")
        else:
            await update.message.reply_text(f"Вещь с названием '{name}' не найдена 😢")
    except Exception as e:
        await update.message.reply_text(f"Ошибка: {e}")


app = ApplicationBuilder().token(TOKEN).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("list", list_items))
app.add_handler(CommandHandler("add", add_item))
app.add_handler(CommandHandler("remove", remove_item))

app.run_polling()