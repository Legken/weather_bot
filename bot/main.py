import os
import random

from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup, Update
from telegram.ext import ApplicationBuilder, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

from color_utils import average_color_score
from wardrobe import Wardrobe
from weather import geocode_city, get_weather

ADD_NAME = "ADD_NAME"
ADD_COLOR = "ADD_COLOR"
ADD_TYPE = "ADD_TYPE"
ADD_MIN_TEMP = "ADD_MIN_TEMP"
ADD_MAX_TEMP = "ADD_MAX_TEMP"
ADD_WATERPROOF = "ADD_WATERPROOF"
ADD_PHOTO = "ADD_PHOTO"
REMOVE_ITEM = "REMOVE_ITEM"
SET_LOCATION = "SET_LOCATION"

SKIP_PHOTO = "⏭ Пропустить фото"
SHOW_WARDROBE_TEXT = "👕 Показать гардероб"
ADD_ITEM_TEXT = "➕ Добавить вещь"
REMOVE_ITEM_TEXT = "🗑 Удалить вещь"
WEATHER_TEXT = "🌤 Погода и образ"
CHANGE_LOCATION_TEXT = "📍 Сменить локацию"

load_dotenv()
TOKEN = os.getenv("TELEGRAM_TOKEN")

wardrobe = Wardrobe()

ITEMS_PER_PAGE = 3
OUTFIT_CATEGORIES = {
    "upper": "Верх",
    "lower": "Низ",
    "shoes": "Обувь",
    "headwear": "Головной убор",
}


def main_menu():
    keyboard = [
        [KeyboardButton(SHOW_WARDROBE_TEXT), KeyboardButton(WEATHER_TEXT)],
        [KeyboardButton(ADD_ITEM_TEXT), KeyboardButton(REMOVE_ITEM_TEXT)],
        [KeyboardButton(CHANGE_LOCATION_TEXT)],
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


def cancel_menu():
    return ReplyKeyboardMarkup([[KeyboardButton("❌ Отмена")]], resize_keyboard=True)


def photo_menu():
    return ReplyKeyboardMarkup(
        [[KeyboardButton(SKIP_PHOTO)], [KeyboardButton("❌ Отмена")]],
        resize_keyboard=True,
    )


def location_menu():
    return ReplyKeyboardMarkup(
        [
            [KeyboardButton("📍 Отправить геолокацию", request_location=True)],
            [KeyboardButton("❌ Отмена")],
        ],
        resize_keyboard=True,
    )


def weather_outfit_keyboard():
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("Заменить верх", callback_data="swap_upper"),
                InlineKeyboardButton("Заменить низ", callback_data="swap_lower"),
            ],
            [
                InlineKeyboardButton("Заменить обувь", callback_data="swap_shoes"),
                InlineKeyboardButton("Заменить головной убор", callback_data="swap_headwear"),
            ],
            [
                InlineKeyboardButton("Показать образ целиком", callback_data="show_full_outfit"),
            ],
        ]
    )


def format_item_caption(item):
    waterproof = "да" if item["waterproof"] else "нет"
    temp = f"{item['min_temp']} … {item['max_temp']} °C"
    return (
        f"ID {item['id']}\n"
        f"{item['name']}\n"
        f"Цвет: {item['color']}\n"
        f"Тип: {item['type']}\n"
        f"Температура: {temp}\n"
        f"Непромокаемая: {waterproof}"
    )


def build_page_controls(items, page):
    total = len(items)
    total_pages = max(1, (total + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE)

    keyboard = []
    row = []
    if page > 0:
        row.append(InlineKeyboardButton("← Предыдущая", callback_data=f"page_{page - 1}"))
    if (page + 1) * ITEMS_PER_PAGE < total:
        row.append(InlineKeyboardButton("Следующая →", callback_data=f"page_{page + 1}"))
    if row:
        keyboard.append(row)

    return (
        f"Твой гардероб: страница {page + 1} из {total_pages}",
        InlineKeyboardMarkup(keyboard) if keyboard else None,
    )


def classify_item(item):
    type_text = item.get("type", "").lower()
    mapping = {
        "upper": ["верх", "курт", "пальто", "пухов", "ветров", "кофт", "свит", "худи", "футбол", "рубаш", "толст", "жилет", "плащ"],
        "lower": ["низ", "штаны", "брюк", "джинс", "шорт", "юбк", "леггин", "трико"],
        "shoes": ["обув", "ботин", "кроссов", "кед", "сапог", "туф", "сланц", "тап", "сандал"],
        "headwear": ["голов", "шап", "кеп", "панам", "шляп", "капюш"],
    }

    for category, keywords in mapping.items():
        if any(keyword in type_text for keyword in keywords):
            return category
    return None


def choose_item_for_weather(items, temperature, is_wet, chosen_items=None):
    if not items:
        return None, ["Нет вещей в этой категории."]

    chosen_items = chosen_items or []
    suitable = [item for item in items if item["min_temp"] <= temperature <= item["max_temp"]]
    warnings = []

    if suitable:
        waterproof_candidates = [item for item in suitable if item.get("waterproof")]
        candidate_pool = waterproof_candidates if is_wet and waterproof_candidates else suitable
    else:
        candidate_pool = items

    scored_candidates = []
    for candidate in candidate_pool:
        score = average_color_score(candidate, chosen_items)
        score += random.random() * 0.05
        scored_candidates.append((score, candidate))

    scored_candidates.sort(key=lambda pair: pair[0], reverse=True)
    chosen = scored_candidates[0][1]

    if not suitable:
        if temperature < chosen["min_temp"]:
            warnings.append("может быть прохладно")
        elif temperature > chosen["max_temp"]:
            warnings.append("может быть жарко")

    if is_wet and not chosen.get("waterproof"):
        warnings.append("можно промокнуть")

    return chosen, warnings


def build_grouped_items(items):
    grouped_items = {category: [] for category in OUTFIT_CATEGORIES}
    for item in items:
        category = classify_item(item)
        if category:
            grouped_items[category].append(item)
    return grouped_items


def build_outfit_selection(grouped_items, weather_data):
    selections = {}
    chosen_items = []
    for category in OUTFIT_CATEGORIES:
        chosen, warnings = choose_item_for_weather(
            grouped_items[category],
            weather_data["temperature"],
            weather_data["is_wet"],
            chosen_items=chosen_items,
        )
        selections[category] = {
            "item": chosen,
            "warnings": warnings,
        }
        if chosen:
            chosen_items.append(chosen)
    return selections


def format_location_name(location):
    if not location:
        return "не указана"
    return location.get("name") or "Моя геолокация"


def format_outfit_message(location, weather_data, selections):
    lines = []
    warnings = []

    for category, label in OUTFIT_CATEGORIES.items():
        chosen = selections[category]["item"]
        item_warnings = selections[category]["warnings"]
        if chosen:
            lines.append(f"{label}: #{chosen['id']} {chosen['name']}")
            if item_warnings:
                warnings.append(f"{label}: {', '.join(item_warnings)}.")
        else:
            warnings.append(f"{label}: в гардеробе нет вещей этой категории.")

    precipitation_note = "да" if weather_data["is_wet"] else "нет"
    text_parts = [
        f"Погода для: {format_location_name(location)}",
        f"Сейчас: {weather_data['description']}, {weather_data['temperature']} °C",
        f"Осадки вероятны: {precipitation_note}",
        "",
        "Рекомендую надеть:",
        *lines,
    ]

    if warnings:
        text_parts.extend(["", "Предупреждения:", *[f"• {warning}" for warning in warnings]])

    return "\n".join(text_parts)


def save_weather_session(context: ContextTypes.DEFAULT_TYPE, location, weather_data, selections):
    context.user_data["weather_location_snapshot"] = location
    context.user_data["weather_data_snapshot"] = weather_data
    context.user_data["weather_outfit_selection"] = {
        category: {
            "item_id": selections[category]["item"]["id"] if selections[category]["item"] else None,
            "warnings": selections[category]["warnings"],
        }
        for category in OUTFIT_CATEGORIES
    }


def restore_outfit_selection(items, context: ContextTypes.DEFAULT_TYPE):
    grouped_items = build_grouped_items(items)
    saved_selection = context.user_data.get("weather_outfit_selection", {})
    selections = {}

    for category in OUTFIT_CATEGORIES:
        item_id = saved_selection.get(category, {}).get("item_id")
        chosen_item = next((item for item in grouped_items[category] if item["id"] == item_id), None)
        selections[category] = {
            "item": chosen_item,
            "warnings": saved_selection.get(category, {}).get("warnings", []),
        }

    return grouped_items, selections


def choose_alternative_item(items, weather_data, current_item_id, chosen_items=None):
    alternatives = [item for item in items if item.get("id") != current_item_id]
    if not alternatives:
        return None, None

    return choose_item_for_weather(
        alternatives,
        weather_data["temperature"],
        weather_data["is_wet"],
        chosen_items=chosen_items,
    )


def rebuild_selected_items(selections, skip_category=None):
    selected_items = []
    for category in OUTFIT_CATEGORIES:
        if category == skip_category:
            continue
        item = selections[category]["item"]
        if item:
            selected_items.append(item)
    return selected_items


async def cleanup_wardrobe_messages(context: ContextTypes.DEFAULT_TYPE, chat_id: int):
    message_ids = context.user_data.pop("wardrobe_item_message_ids", [])
    for message_id in message_ids:
        try:
            await context.bot.delete_message(chat_id=chat_id, message_id=message_id)
        except Exception:
            pass


async def send_wardrobe_page(chat_id: int, context: ContextTypes.DEFAULT_TYPE, items, page: int):
    await cleanup_wardrobe_messages(context, chat_id)

    start = page * ITEMS_PER_PAGE
    end = start + ITEMS_PER_PAGE
    page_items = items[start:end]
    sent_ids = []

    for item in page_items:
        caption = format_item_caption(item)
        if item.get("photo_file_id"):
            message = await context.bot.send_photo(chat_id=chat_id, photo=item["photo_file_id"], caption=caption)
        else:
            message = await context.bot.send_message(chat_id=chat_id, text=caption)
        sent_ids.append(message.message_id)

    context.user_data["wardrobe_item_message_ids"] = sent_ids


async def show_wardrobe(update: Update, context: ContextTypes.DEFAULT_TYPE, page: int = 0, edit_navigation: bool = False):
    chat_id = update.effective_chat.id
    items = wardrobe.list_items(update.effective_user.id)

    if not items:
        await cleanup_wardrobe_messages(context, chat_id)
        if edit_navigation and update.callback_query:
            await update.callback_query.edit_message_text("Гардероб пуст 🫙")
        else:
            await update.effective_message.reply_text("Гардероб пуст 🫙", reply_markup=main_menu())
        return

    context.user_data["page"] = page
    await send_wardrobe_page(chat_id, context, items, page)

    text, reply_markup = build_page_controls(items, page)
    if edit_navigation and update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=reply_markup)
    else:
        await update.effective_message.reply_text(text, reply_markup=reply_markup or main_menu())


async def ask_for_location(update: Update, context: ContextTypes.DEFAULT_TYPE, after_action=None):
    context.user_data["state"] = SET_LOCATION
    context.user_data["after_location_action"] = after_action
    await update.effective_message.reply_text(
        "Отправь геолокацию кнопкой ниже или напиши город текстом.",
        reply_markup=location_menu(),
    )


async def show_weather_and_outfit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    location = wardrobe.get_weather_location(update.effective_user.id)
    if not location:
        await ask_for_location(update, context, after_action="weather")
        return

    items = wardrobe.list_items(update.effective_user.id)
    if not items:
        await update.effective_message.reply_text(
            "Сначала добавь вещи в гардероб, чтобы я мог подобрать образ.",
            reply_markup=main_menu(),
        )
        return

    try:
        weather_data = get_weather(location["latitude"], location["longitude"])
    except Exception:
        await update.effective_message.reply_text(
            "Не получилось получить погоду. Попробуй позже или смени локацию.",
            reply_markup=main_menu(),
        )
        return

    grouped_items = build_grouped_items(items)
    selections = build_outfit_selection(grouped_items, weather_data)
    save_weather_session(context, location, weather_data, selections)

    text = format_outfit_message(location, weather_data, selections)
    await update.effective_message.reply_text(text, reply_markup=weather_outfit_keyboard())


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    wardrobe.ensure_user(update.effective_user.id)
    await update.message.reply_text(
        "Привет! Это твой гардероб-бот 👕\nВыбери действие ниже ↓",
        reply_markup=main_menu(),
    )


async def handle_location_setup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message
    text = message.text.strip() if message and message.text else None

    if text == "❌ Отмена":
        context.user_data.clear()
        await update.effective_message.reply_text("Действие отменено 👌", reply_markup=main_menu())
        return

    location_data = None
    if message.location:
        latitude = message.location.latitude
        longitude = message.location.longitude
        location_data = {
            "name": f"Текущая геолокация ({latitude:.4f}, {longitude:.4f})",
            "latitude": latitude,
            "longitude": longitude,
            "source": "telegram_location",
        }
    elif text:
        try:
            location_data = geocode_city(text)
        except Exception:
            await update.effective_message.reply_text(
                "Не получилось найти этот город. Попробуй ещё раз или отправь геолокацию.",
                reply_markup=location_menu(),
            )
            return

        if not location_data:
            await update.effective_message.reply_text(
                "Я не нашёл такой город. Попробуй ещё раз или отправь геолокацию.",
                reply_markup=location_menu(),
            )
            return
    else:
        await update.effective_message.reply_text(
            "Отправь геолокацию кнопкой ниже или напиши город текстом.",
            reply_markup=location_menu(),
        )
        return

    wardrobe.set_weather_location(update.effective_user.id, location_data)
    after_action = context.user_data.get("after_location_action")
    context.user_data.clear()

    await update.effective_message.reply_text(
        f"Локация для погоды сохранена: {format_location_name(location_data)} ✅",
        reply_markup=main_menu(),
    )

    if after_action == "weather":
        await show_weather_and_outfit(update, context)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state = context.user_data.get("state")
    if state:
        if state == SET_LOCATION:
            await handle_location_setup(update, context)
        else:
            await handle_add_steps(update, context)
        return

    if not update.message or (not update.message.text and not update.message.location):
        await update.effective_message.reply_text("Сейчас я жду команду из меню.", reply_markup=main_menu())
        return

    text = update.message.text.strip() if update.message.text else None

    if text == "❌ Отмена":
        context.user_data.clear()
        await update.message.reply_text("Действие отменено 👌", reply_markup=main_menu())
        return

    if text == SHOW_WARDROBE_TEXT:
        await show_wardrobe(update, context)
    elif text == ADD_ITEM_TEXT:
        context.user_data["state"] = ADD_NAME
        context.user_data["item"] = {}
        await update.message.reply_text("Как называется вещь? 👕", reply_markup=cancel_menu())
    elif text == REMOVE_ITEM_TEXT:
        context.user_data["state"] = REMOVE_ITEM
        await update.message.reply_text("Введи id вещи, которую хочешь удалить 🗑", reply_markup=cancel_menu())
    elif text == WEATHER_TEXT:
        await show_weather_and_outfit(update, context)
    elif text == CHANGE_LOCATION_TEXT:
        await ask_for_location(update, context)
    else:
        await update.message.reply_text("Выбери действие из меню ↓", reply_markup=main_menu())


async def handle_add_steps(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message
    text = message.text.strip() if message and message.text else None
    state = context.user_data.get("state")
    item = context.user_data.setdefault("item", {})

    if text == "❌ Отмена":
        context.user_data.clear()
        await update.effective_message.reply_text("Действие отменено 👌", reply_markup=main_menu())
        return

    if state == ADD_NAME:
        if not text:
            await update.effective_message.reply_text("Пришли текстовое название вещи.", reply_markup=cancel_menu())
            return
        item["name"] = text
        context.user_data["state"] = ADD_COLOR
        await update.effective_message.reply_text("Какой цвет? 🎨", reply_markup=cancel_menu())

    elif state == ADD_COLOR:
        if not text:
            await update.effective_message.reply_text("Пришли цвет текстом.", reply_markup=cancel_menu())
            return
        item["color"] = text
        context.user_data["state"] = ADD_TYPE
        await update.effective_message.reply_text(
            "Тип вещи? (верх / низ / обувь / головной убор / ...)",
            reply_markup=cancel_menu(),
        )

    elif state == ADD_TYPE:
        if not text:
            await update.effective_message.reply_text("Пришли тип вещи текстом.", reply_markup=cancel_menu())
            return
        item["type_"] = text
        context.user_data["state"] = ADD_MIN_TEMP
        await update.effective_message.reply_text(
            "Минимальная комфортная температура (°C)?\n(можно отрицательное число)",
            reply_markup=cancel_menu(),
        )

    elif state == ADD_MIN_TEMP:
        if not text:
            await update.effective_message.reply_text("Нужно ввести число.", reply_markup=cancel_menu())
            return
        try:
            item["min_temp"] = int(text)
            context.user_data["state"] = ADD_MAX_TEMP
            await update.effective_message.reply_text(
                "Максимальная комфортная температура (°C)?",
                reply_markup=cancel_menu(),
            )
        except ValueError:
            await update.effective_message.reply_text(
                "Нужно ввести целое число, например: -5, 0, 18",
                reply_markup=cancel_menu(),
            )

    elif state == ADD_MAX_TEMP:
        if not text:
            await update.effective_message.reply_text("Нужно ввести число.", reply_markup=cancel_menu())
            return
        try:
            value = int(text)
            min_t = item.get("min_temp")
            if min_t is not None and value < min_t:
                await update.effective_message.reply_text(
                    f"Макс температура ({value}) ниже минимальной ({min_t}). Попробуй ещё раз:",
                    reply_markup=cancel_menu(),
                )
                return
            item["max_temp"] = value
            context.user_data["state"] = ADD_WATERPROOF
            await update.effective_message.reply_text(
                "Вещь непромокаемая? Ответь: Да или Нет",
                reply_markup=ReplyKeyboardMarkup([["Да", "Нет"]], one_time_keyboard=True, resize_keyboard=True),
            )
        except ValueError:
            await update.effective_message.reply_text(
                "Нужно ввести целое число, например: 5, 20, 30",
                reply_markup=cancel_menu(),
            )

    elif state == ADD_WATERPROOF:
        if not text:
            await update.effective_message.reply_text("Ответь текстом: Да или Нет.", reply_markup=cancel_menu())
            return
        text_lower = text.lower().strip()
        item["waterproof"] = text_lower.startswith("да") or text_lower in ("yes", "y", "true", "+", "1")
        context.user_data["state"] = ADD_PHOTO
        await update.effective_message.reply_text(
            "Пришли фото вещи или нажми «Пропустить фото».",
            reply_markup=photo_menu(),
        )

    elif state == ADD_PHOTO:
        photo_file_id = None
        if message.photo:
            photo_file_id = message.photo[-1].file_id
        elif text == SKIP_PHOTO:
            photo_file_id = None
        else:
            await update.effective_message.reply_text(
                "Пришли фото вещи или нажми «Пропустить фото».",
                reply_markup=photo_menu(),
            )
            return

        added_item = wardrobe.add_item(
            user_id=update.effective_user.id,
            name=item["name"],
            color=item["color"],
            type_=item["type_"],
            min_temp=item["min_temp"],
            max_temp=item["max_temp"],
            waterproof=item["waterproof"],
            photo_file_id=photo_file_id,
        )
        context.user_data.clear()

        success_text = f"Вещь «{added_item['name']}» добавлена успешно ✅\nЕё id: {added_item['id']}"
        if added_item.get("photo_file_id"):
            await update.effective_message.reply_photo(
                photo=added_item["photo_file_id"],
                caption=success_text,
                reply_markup=main_menu(),
            )
        else:
            await update.effective_message.reply_text(success_text, reply_markup=main_menu())

    elif state == REMOVE_ITEM:
        if not text:
            await update.effective_message.reply_text(
                "Нужно ввести числовой id вещи, например: 1",
                reply_markup=cancel_menu(),
            )
            return

        try:
            item_id = int(text)
        except ValueError:
            await update.effective_message.reply_text(
                "Нужно ввести числовой id вещи, например: 1",
                reply_markup=cancel_menu(),
            )
            return

        found_item = wardrobe.get_item(update.effective_user.id, item_id)
        if not found_item:
            context.user_data.clear()
            await update.effective_message.reply_text(
                f"Вещь с id {item_id} не найдена 😕",
                reply_markup=main_menu(),
            )
            return

        keyboard = InlineKeyboardMarkup(
            [[
                InlineKeyboardButton("Да, удалить", callback_data=f"delete_confirm_{item_id}"),
                InlineKeyboardButton("Отмена", callback_data="delete_cancel"),
            ]]
        )
        context.user_data.clear()
        await update.effective_message.reply_text(
            f"Удалить вещь #{found_item['id']} «{found_item['name']}»?",
            reply_markup=keyboard,
        )


async def handle_swap_callback(update: Update, context: ContextTypes.DEFAULT_TYPE, category: str):
    weather_data = context.user_data.get("weather_data_snapshot")
    location = context.user_data.get("weather_location_snapshot")
    if not weather_data or not location:
        await update.callback_query.answer("Сначала запроси погоду заново.", show_alert=True)
        return

    items = wardrobe.list_items(update.effective_user.id)
    grouped_items, selections = restore_outfit_selection(items, context)

    current_item = selections[category]["item"]
    current_item_id = current_item["id"] if current_item else None
    replacement, replacement_warnings = choose_alternative_item(
        grouped_items[category],
        weather_data,
        current_item_id,
        chosen_items=rebuild_selected_items(selections, skip_category=category),
    )

    if not replacement:
        await update.callback_query.answer("Для этой категории больше нет вариантов.", show_alert=True)
        return

    selections[category] = {
        "item": replacement,
        "warnings": replacement_warnings,
    }
    save_weather_session(context, location, weather_data, selections)

    text = format_outfit_message(location, weather_data, selections)
    await update.callback_query.edit_message_text(text, reply_markup=weather_outfit_keyboard())


async def show_full_outfit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    items = wardrobe.list_items(update.effective_user.id)
    _, selections = restore_outfit_selection(items, context)

    ordered_categories = ["headwear", "upper", "lower", "shoes"]
    order_labels = {
        "headwear": "Голова",
        "upper": "Верх",
        "lower": "Низ",
        "shoes": "Обувь",
    }

    selected_items = []
    for category in ordered_categories:
        item = selections[category]["item"]
        if item:
            selected_items.append((order_labels[category], item))

    if not selected_items:
        await update.callback_query.answer("Сначала запроси образ.", show_alert=True)
        return

    await context.bot.send_message(chat_id=update.effective_chat.id, text="Образ целиком:")

    for label, item in selected_items:
        caption = f"{label}\n\n{format_item_caption(item)}"
        if item.get("photo_file_id"):
            await context.bot.send_photo(
                chat_id=update.effective_chat.id,
                photo=item["photo_file_id"],
                caption=caption,
            )
        else:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text=caption,
            )


async def handle_callbacks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data or ""

    if data.startswith("page_"):
        try:
            new_page = int(data.split("_")[1])
        except (IndexError, ValueError):
            await query.edit_message_text("Ошибка пагинации 😕")
            return

        items = wardrobe.list_items(update.effective_user.id)
        total_pages = max(1, (len(items) + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE)
        if new_page < 0 or new_page >= total_pages:
            await query.answer("Страница недоступна", show_alert=True)
            return

        await show_wardrobe(update, context, page=new_page, edit_navigation=True)
        return

    if data == "delete_cancel":
        await query.edit_message_text("Удаление отменено 👌")
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Выбери действие из меню ↓",
            reply_markup=main_menu(),
        )
        return

    if data.startswith("delete_confirm_"):
        try:
            item_id = int(data.removeprefix("delete_confirm_"))
        except ValueError:
            await query.edit_message_text("Некорректный id для удаления.")
            return

        removed = wardrobe.remove_item(update.effective_user.id, item_id)
        if removed:
            await query.edit_message_text(f"Вещь #{removed['id']} «{removed['name']}» удалена 🗑️")
        else:
            await query.edit_message_text(f"Вещь с id {item_id} уже не найдена.")
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Выбери действие из меню ↓",
            reply_markup=main_menu(),
        )
        return

    if data.startswith("swap_"):
        category = data.removeprefix("swap_")
        if category not in OUTFIT_CATEGORIES:
            await query.answer("Неизвестная категория.", show_alert=True)
            return
        await handle_swap_callback(update, context, category)
        return

    if data == "show_full_outfit":
        await show_full_outfit(update, context)


def main():
    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler((filters.TEXT | filters.PHOTO | filters.LOCATION) & ~filters.COMMAND, handle_message))
    app.add_handler(CallbackQueryHandler(handle_callbacks))

    print("Бот запущен...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
