import logging
from datetime import date

from telegram import Update
from telegram.ext import ContextTypes, ConversationHandler

import database as db
from config import ADMIN_CHAT_ID, WORKSHOP_DESCRIPTION, WORKSHOP_NAME
from keyboards import (
    cancel_keyboard,
    confirm_booking_keyboard,
    format_calendar_text,
    format_date_ru,
    format_price_list_text,
    format_service_centers_text,
    format_status_ru,
    main_menu_keyboard,
    phone_keyboard,
    promo_keyboard,
    time_picker_keyboard,
    date_picker_keyboard,
)

logger = logging.getLogger(__name__)

BOOK_DATE, BOOK_TIME, BOOK_DEVICE, BOOK_PROMO, BOOK_NAME, BOOK_PHONE, ASK_QUESTION = range(7)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"⚡ Добро пожаловать в <b>{WORKSHOP_NAME}</b>!\n\n"
        f"{WORKSHOP_DESCRIPTION}\n\n"
        "Выберите действие в меню ниже:",
        parse_mode="HTML",
        reply_markup=main_menu_keyboard(),
    )


async def show_calendar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = format_calendar_text()
    await update.message.reply_text(text, parse_mode="HTML")


async def show_price_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = format_price_list_text()
    await update.message.reply_text(text, parse_mode="HTML")


async def show_service_centers(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = format_service_centers_text()
    await update.message.reply_text(text, parse_mode="HTML")


async def show_my_appointments(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    with db.get_db() as conn:
        rows = conn.execute(
            """SELECT * FROM appointments
               WHERE user_id = ? AND status IN ('active', 'pending')
               ORDER BY appointment_date, time_slot""",
            (user_id,),
        ).fetchall()

    if not rows:
        await update.message.reply_text("У вас нет активных записей.")
        return

    lines = ["📋 <b>Ваши записи:</b>\n"]
    for row in rows:
        apt = dict(row)
        entry = (
            f"• #{apt['id']} — {format_date_ru(apt['appointment_date'])}, "
            f"{apt['time_slot']} ({format_status_ru(apt['status'])})"
        )
        if apt.get("device"):
            entry += f" — {apt['device']}"
        lines.append(entry)
    await update.message.reply_text("\n".join(lines), parse_mode="HTML")


async def start_booking(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "📅 Выберите дату для записи:",
        reply_markup=date_picker_keyboard("book"),
    )
    return BOOK_DATE


async def book_date_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = query.data
    if data == "book:cancel":
        await query.edit_message_text("Запись отменена.")
        return ConversationHandler.END

    if data == "book:back_date":
        await query.edit_message_text(
            "📅 Выберите дату для записи:",
            reply_markup=date_picker_keyboard("book"),
        )
        return BOOK_DATE

    if data.startswith("book:date:"):
        date_str = data.split(":")[-1]
        context.user_data["appointment_date"] = date_str
        await query.edit_message_text(
            f"🕐 Выберите время на {format_date_ru(date_str)}:",
            reply_markup=time_picker_keyboard("book", date_str),
        )
        return BOOK_TIME

    return BOOK_DATE


async def book_time_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = query.data
    if data == "book:cancel":
        await query.edit_message_text("Запись отменена.")
        return ConversationHandler.END

    if data == "book:back_date":
        await query.edit_message_text(
            "📅 Выберите дату для записи:",
            reply_markup=date_picker_keyboard("book"),
        )
        return BOOK_DATE

    if data.startswith("book:time:"):
        payload = data[len("book:time:"):]
        date_str, time_slot = payload.split("|")
        context.user_data["appointment_date"] = date_str
        context.user_data["time_slot"] = time_slot
        await query.edit_message_text(
            f"📋 Подтвердите запись:\n\n"
            f"📅 {format_date_ru(date_str)}\n"
            f"🕐 {time_slot}\n\n"
            "Нажмите «Подтвердить» для продолжения.",
            reply_markup=confirm_booking_keyboard(date_str, time_slot),
        )
        return BOOK_TIME

    if data.startswith("book:confirm:"):
        payload = data[len("book:confirm:"):]
        date_str, time_slot = payload.split("|")
        context.user_data["appointment_date"] = date_str
        context.user_data["time_slot"] = time_slot
        await query.edit_message_text("🔧 Что ремонтируем?")
        await query.message.reply_text(
            "Опишите, что нужно отремонтировать (например: электросамокат Xiaomi):",
            reply_markup=cancel_keyboard(),
        )
        return BOOK_DEVICE

    return BOOK_TIME


async def book_device(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "❌ Отмена":
        await update.message.reply_text(
            "Запись отменена.", reply_markup=main_menu_keyboard()
        )
        return ConversationHandler.END

    device = update.message.text.strip()
    if len(device) < 2:
        await update.message.reply_text(
            "Слишком короткое описание. Опишите, что нужно отремонтировать:"
        )
        return BOOK_DEVICE

    context.user_data["device"] = device
    await update.message.reply_text(
        "🎟 Есть промокод? Введите его или нажмите «Пропустить»:",
        reply_markup=promo_keyboard(),
    )
    return BOOK_PROMO


async def book_promo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "❌ Отмена":
        await update.message.reply_text(
            "Запись отменена.", reply_markup=main_menu_keyboard()
        )
        return ConversationHandler.END

    text = update.message.text.strip()

    if text == "⏭ Пропустить":
        context.user_data["promo_code"] = ""
        context.user_data["discount_percent"] = 0
    else:
        promo = db.get_promo_code(text)
        if not promo:
            await update.message.reply_text(
                "❌ Такой промокод не найден. Проверьте код и попробуйте ещё раз, "
                "или нажмите «Пропустить»:",
                reply_markup=promo_keyboard(),
            )
            return BOOK_PROMO
        context.user_data["promo_code"] = promo["code"]
        context.user_data["discount_percent"] = promo["discount_percent"]
        await update.message.reply_text(
            f"✅ Промокод применён! Скидка {promo['discount_percent']}%."
        )

    await update.message.reply_text(
        "✏️ Введите ваше имя:",
        reply_markup=cancel_keyboard(),
    )
    return BOOK_NAME


async def book_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "❌ Отмена":
        await update.message.reply_text(
            "Запись отменена.", reply_markup=main_menu_keyboard()
        )
        return ConversationHandler.END

    name = update.message.text.strip()
    if len(name) < 2:
        await update.message.reply_text("Имя слишком короткое. Введите ещё раз:")
        return BOOK_NAME

    context.user_data["full_name"] = name
    await update.message.reply_text(
        "📱 Отправьте номер телефона (кнопкой или вручную):",
        reply_markup=phone_keyboard(),
    )
    return BOOK_PHONE


async def book_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "❌ Отмена":
        await update.message.reply_text(
            "Запись отменена.", reply_markup=main_menu_keyboard()
        )
        return ConversationHandler.END

    if update.message.contact:
        phone = update.message.contact.phone_number
    else:
        phone = update.message.text.strip()

    date_str = context.user_data.get("appointment_date")
    time_slot = context.user_data.get("time_slot")
    full_name = context.user_data.get("full_name")
    device = context.user_data.get("device", "")
    promo_code = context.user_data.get("promo_code", "")
    discount_percent = context.user_data.get("discount_percent", 0)

    if time_slot in db.get_booked_slots(date_str):
        await update.message.reply_text(
            "😔 К сожалению, это время уже занято. Попробуйте другое.",
            reply_markup=main_menu_keyboard(),
        )
        return ConversationHandler.END

    user = update.effective_user
    apt_id = db.create_appointment(
        user_id=user.id,
        username=user.username,
        full_name=full_name,
        phone=phone,
        appointment_date=date_str,
        time_slot=time_slot,
        device=device,
        promo_code=promo_code,
        discount_percent=discount_percent,
    )

    apt = db.get_appointment(apt_id)
    from keyboards import format_appointment

    await update.message.reply_text(
        f"⏳ Заявка на запись создана и ожидает подтверждения администратора!\n\n"
        f"{format_appointment(apt)}\n\n"
        "Мы сообщим вам, как только запись будет подтверждена.",
        reply_markup=main_menu_keyboard(),
    )

    admin_text = (
        f"🆕 <b>Новая запись #{apt_id} — требует подтверждения</b>\n\n"
        f"{format_appointment(apt)}\n"
        f"👤 Telegram: @{user.username or '—'} (ID: {user.id})"
    )
    from keyboards import pending_appointment_keyboard

    await notify_admin(
        context, admin_text, reply_markup=pending_appointment_keyboard(apt_id)
    )

    context.user_data.clear()
    return ConversationHandler.END


async def start_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "❓ Напишите ваш вопрос. Мы ответим в ближайшее время:",
        reply_markup=cancel_keyboard(),
    )
    return ASK_QUESTION


async def receive_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "❌ Отмена":
        await update.message.reply_text(
            "Отменено.", reply_markup=main_menu_keyboard()
        )
        return ConversationHandler.END

    text = update.message.text.strip()
    if len(text) < 5:
        await update.message.reply_text("Вопрос слишком короткий. Напишите подробнее:")
        return ASK_QUESTION

    user = update.effective_user
    q_id = db.create_question(
        user_id=user.id,
        username=user.username,
        full_name=user.full_name or "Пользователь",
        text=text,
    )

    await update.message.reply_text(
        f"✅ Ваш вопрос #{q_id} принят! Мы ответим в ближайшее время.",
        reply_markup=main_menu_keyboard(),
    )

    admin_text = (
        f"❓ <b>Новый вопрос #{q_id}</b>\n\n"
        f"👤 {user.full_name} (@{user.username or '—'}, ID: {user.id})\n"
        f"💬 {text}"
    )
    await notify_admin(context, admin_text)
    return ConversationHandler.END


async def cancel_conversation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Отменено.", reply_markup=main_menu_keyboard()
    )
    return ConversationHandler.END


async def notify_admin(context: ContextTypes.DEFAULT_TYPE, text: str, reply_markup=None):
    if not ADMIN_CHAT_ID:
        logger.warning("ADMIN_CHAT_ID не задан — уведомление не отправлено")
        return
    try:
        await context.bot.send_message(
            chat_id=ADMIN_CHAT_ID,
            text=text,
            parse_mode="HTML",
            reply_markup=reply_markup,
        )
    except Exception as e:
        logger.error("Не удалось отправить в админ-чат: %s", e)
