import logging
import re

from telegram import Update
from telegram.ext import ContextTypes, ConversationHandler

import database as db
from config import ADMIN_PASSWORD
from keyboards import (
    admin_menu_keyboard,
    appointment_actions_keyboard,
    appointments_list_keyboard,
    date_picker_keyboard,
    format_appointment,
    format_calendar_text,
    format_date_ru,
    pending_appointment_detail_keyboard,
    pending_appointments_keyboard,
    price_list_keyboard,
    promo_list_keyboard,
    questions_list_keyboard,
    service_centers_keyboard,
    slot_delete_keyboard,
    slots_keyboard,
    time_picker_keyboard,
    working_days_keyboard,
)

logger = logging.getLogger(__name__)

ADMIN_PASSWORD_INPUT = 100

authenticated_admins: set[int] = set()


def is_admin_authenticated(user_id: int) -> bool:
    return user_id in authenticated_admins


async def admin_entry(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if is_admin_authenticated(user_id):
        await show_admin_menu(update, context)
        return ConversationHandler.END

    await update.message.reply_text("🔐 Введите пароль администратора:")
    return ADMIN_PASSWORD_INPUT


async def admin_password_check(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text.strip() != ADMIN_PASSWORD:
        await update.message.reply_text("❌ Неверный пароль. Попробуйте снова или /start")
        return ConversationHandler.END

    authenticated_admins.add(update.effective_user.id)
    await show_admin_menu(update, context)
    return ConversationHandler.END


async def show_admin_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, edit=False):
    pending_count = len(db.get_pending_appointments())
    text = "🔧 <b>Админ-панель — Точка тока</b>\n\n"
    if pending_count:
        text += f"🆕 Новых записей на подтверждение: {pending_count}\n\n"
    text += "Выберите действие:"
    markup = admin_menu_keyboard()

    if edit and update.callback_query:
        await update.callback_query.edit_message_text(
            text, parse_mode="HTML", reply_markup=markup
        )
    elif update.callback_query:
        await update.callback_query.message.reply_text(
            text, parse_mode="HTML", reply_markup=markup
        )
    elif update.message:
        await update.message.reply_text(
            text, parse_mode="HTML", reply_markup=markup
        )


async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id

    if not is_admin_authenticated(user_id):
        await query.answer("Сначала войдите: /admin", show_alert=True)
        return

    data = query.data
    await query.answer()

    if data == "adm:noop":
        return

    if data == "adm:logout":
        authenticated_admins.discard(user_id)
        await query.edit_message_text("🚪 Вы вышли из админ-панели.")
        return

    if data == "adm:back":
        await show_admin_menu(update, context, edit=True)
        return

    if data == "adm:pending":
        apts = db.get_pending_appointments()
        await query.edit_message_text(
            f"🆕 <b>Новые записи, ожидающие подтверждения ({len(apts)})</b>",
            parse_mode="HTML",
            reply_markup=pending_appointments_keyboard(apts),
        )
        return

    if data.startswith("adm:pending_apt:"):
        apt_id = int(data.split(":")[-1])
        apt = db.get_appointment(apt_id)
        if not apt or apt["status"] != "pending":
            await query.edit_message_text(
                "Запись не найдена или уже обработана.",
                reply_markup=pending_appointments_keyboard(db.get_pending_appointments()),
            )
            return
        await query.edit_message_text(
            format_appointment(apt),
            reply_markup=pending_appointment_detail_keyboard(apt_id),
        )
        return

    if data.startswith("adm:confirm_apt:"):
        apt_id = int(data.split(":")[-1])
        apt = db.get_appointment(apt_id)
        if not apt or apt["status"] != "pending":
            await query.edit_message_text("⚠️ Запись уже обработана или не найдена.")
            return
        db.confirm_appointment(apt_id)
        apt = db.get_appointment(apt_id)
        try:
            await context.bot.send_message(
                chat_id=apt["user_id"],
                text=(
                    f"✅ Ваша запись #{apt_id} подтверждена!\n\n"
                    f"{format_appointment(apt)}"
                ),
                parse_mode="HTML",
            )
        except Exception as e:
            logger.warning("Не удалось уведомить пользователя: %s", e)
        await query.edit_message_text(
            f"✅ Запись #{apt_id} подтверждена.\n\n{format_appointment(apt)}",
            parse_mode="HTML",
        )
        return

    if data.startswith("adm:reject_apt:"):
        apt_id = int(data.split(":")[-1])
        apt = db.get_appointment(apt_id)
        if not apt or apt["status"] != "pending":
            await query.edit_message_text("⚠️ Запись уже обработана или не найдена.")
            return
        db.reject_appointment(apt_id)
        apt = db.get_appointment(apt_id)
        try:
            await context.bot.send_message(
                chat_id=apt["user_id"],
                text=(
                    f"❌ К сожалению, ваша запись #{apt_id} на "
                    f"{format_date_ru(apt['appointment_date'])} в {apt['time_slot']} "
                    "отклонена администратором. Попробуйте выбрать другое время."
                ),
            )
        except Exception as e:
            logger.warning("Не удалось уведомить пользователя: %s", e)
        await query.edit_message_text(f"❌ Запись #{apt_id} отклонена.")
        return

    if data == "adm:appointments":
        apts = db.get_active_appointments()
        await query.edit_message_text(
            f"📋 <b>Активные записи ({len(apts)})</b>",
            parse_mode="HTML",
            reply_markup=appointments_list_keyboard(apts),
        )
        return

    if data.startswith("adm:apt:"):
        apt_id = int(data.split(":")[-1])
        apt = db.get_appointment(apt_id)
        if not apt:
            await query.edit_message_text("Запись не найдена.")
            return
        await query.edit_message_text(
            format_appointment(apt),
            reply_markup=appointment_actions_keyboard(apt_id),
        )
        return

    if data.startswith("adm:cancel_apt:"):
        apt_id = int(data.split(":")[-1])
        apt = db.get_appointment(apt_id)
        if apt:
            db.cancel_appointment(apt_id)
            try:
                await context.bot.send_message(
                    chat_id=apt["user_id"],
                    text=(
                        f"❌ Ваша запись #{apt_id} на "
                        f"{format_date_ru(apt['appointment_date'])} "
                        f"в {apt['time_slot']} отменена."
                    ),
                )
            except Exception as e:
                logger.warning("Не удалось уведомить пользователя: %s", e)
        await query.edit_message_text(f"🗑 Запись #{apt_id} отменена.")
        return

    if data.startswith("adm:resched:"):
        apt_id = int(data.split(":")[-1])
        context.user_data["reschedule_apt_id"] = apt_id
        await query.edit_message_text(
            "📅 Выберите новую дату:",
            reply_markup=date_picker_keyboard("resched", show_all_working=True),
        )
        return

    if data.startswith("resched:date:"):
        date_str = data.split(":")[-1]
        apt_id = context.user_data.get("reschedule_apt_id")
        context.user_data["reschedule_date"] = date_str
        await query.edit_message_text(
            f"🕐 Выберите новое время на {format_date_ru(date_str)}:",
            reply_markup=time_picker_keyboard(
                "resched", date_str, exclude_apt_id=apt_id
            ),
        )
        return

    if data.startswith("resched:time:"):
        payload = data[len("resched:time:"):]
        date_str, time_slot = payload.split("|")
        apt_id = context.user_data.get("reschedule_apt_id")
        if not apt_id:
            await query.edit_message_text("Ошибка: запись не выбрана.")
            return

        apt = db.get_appointment(apt_id)
        if not apt:
            await query.edit_message_text("Запись не найдена.")
            return

        old_date = apt["appointment_date"]
        old_time = apt["time_slot"]

        if not db.reschedule_appointment(apt_id, date_str, time_slot):
            await query.edit_message_text(
                "❌ Не удалось перенести — время занято.",
                reply_markup=appointment_actions_keyboard(apt_id),
            )
            return

        apt = db.get_appointment(apt_id)
        try:
            await context.bot.send_message(
                chat_id=apt["user_id"],
                text=(
                    f"🔄 Ваша запись #{apt_id} перенесена:\n"
                    f"Было: {format_date_ru(old_date)}, {old_time}\n"
                    f"Стало: {format_date_ru(date_str)}, {time_slot}"
                ),
            )
        except Exception as e:
            logger.warning("Не удалось уведомить пользователя: %s", e)

        await query.edit_message_text(
            f"✅ Запись #{apt_id} перенесена на "
            f"{format_date_ru(date_str)}, {time_slot}.",
            reply_markup=appointment_actions_keyboard(apt_id),
        )
        return

    if data == "resched:back_date":
        await query.edit_message_text(
            "📅 Выберите новую дату:",
            reply_markup=date_picker_keyboard("resched", show_all_working=True),
        )
        return

    if data in ("resched:cancel", "book:cancel"):
        await show_admin_menu(update, context, edit=True)
        return

    if data == "adm:questions":
        questions = db.get_pending_questions()
        await query.edit_message_text(
            f"❓ <b>Вопросы без ответа ({len(questions)})</b>",
            parse_mode="HTML",
            reply_markup=questions_list_keyboard(questions),
        )
        return

    if data.startswith("adm:q:"):
        q_id = int(data.split(":")[-1])
        question = db.get_question(q_id)
        if not question:
            await query.edit_message_text("Вопрос не найден.")
            return
        context.user_data["admin_mode"] = "answer_question"
        context.user_data["answer_question_id"] = q_id
        await query.edit_message_text(
            f"❓ <b>Вопрос #{q_id}</b>\n\n"
            f"👤 {question['full_name']}\n"
            f"💬 {question['text']}\n\n"
            "✏️ Напишите ответ в следующем сообщении:",
            parse_mode="HTML",
        )
        return

    if data == "adm:workdays":
        await query.edit_message_text(
            "📅 <b>Рабочие дни</b>\nНажмите, чтобы включить/выключить:",
            parse_mode="HTML",
            reply_markup=working_days_keyboard(),
        )
        return

    if data.startswith("adm:wd:"):
        day = int(data.split(":")[-1])
        working = set(db.get_working_days())
        if day in working:
            working.discard(day)
        else:
            working.add(day)
        db.set_working_days(list(working))
        await query.edit_message_text(
            "📅 <b>Рабочие дни</b>\nНажмите, чтобы включить/выключить:",
            parse_mode="HTML",
            reply_markup=working_days_keyboard(),
        )
        return

    if data == "adm:slots":
        times = db.get_slot_times()
        await query.edit_message_text(
            f"⏰ <b>Слоты записи ({len(times)} в день)</b>\n"
            f"Текущие: {', '.join(times)}",
            parse_mode="HTML",
            reply_markup=slots_keyboard(),
        )
        return

    if data.startswith("adm:slot_info:"):
        slot = data.split(":", 2)[-1]
        apts = db.get_active_appointments()
        upcoming = [a for a in apts if a["time_slot"] == slot]
        if upcoming:
            lines = [f"⏰ <b>Слот {slot} — предстоящие записи:</b>\n"]
            for a in upcoming[:10]:
                lines.append(
                    f"• #{a['id']} {format_date_ru(a['appointment_date'])} — "
                    f"{a['full_name']}"
                )
            if len(upcoming) > 10:
                lines.append(f"\n… и ещё {len(upcoming) - 10}")
        else:
            lines = [f"⏰ <b>Слот {slot}</b>\nНа это время пока нет записей."]
        await query.edit_message_text(
            "\n".join(lines), parse_mode="HTML",
            reply_markup=slots_keyboard(),
        )
        return

    if data == "adm:slot_add":
        context.user_data["admin_mode"] = "add_slot"
        await query.edit_message_text(
            "➕ Введите время нового слота в формате ЧЧ:ММ (например, 13:00):"
        )
        return

    if data == "adm:slot_del":
        await query.edit_message_text(
            "➖ Выберите слот для удаления:",
            reply_markup=slot_delete_keyboard(),
        )
        return

    if data.startswith("adm:slot_remove:"):
        slot = data.split(":", 2)[-1]
        times = db.get_slot_times()
        if slot in times:
            times.remove(slot)
            if times:
                db.set_slot_times(times)
                await query.edit_message_text(f"✅ Слот {slot} удалён.")
            else:
                await query.edit_message_text("❌ Нельзя удалить последний слот.")
        await show_admin_menu(update, context)
        return

    if data == "adm:calendar":
        await query.edit_message_text(
            format_calendar_text(), parse_mode="HTML",
            reply_markup=admin_menu_keyboard(),
        )
        return

    if data == "adm:promo":
        promos = db.get_all_promo_codes()
        text = f"🎟 <b>Промокоды ({len(promos)})</b>\nНажмите на промокод, чтобы удалить."
        await query.edit_message_text(
            text, parse_mode="HTML", reply_markup=promo_list_keyboard()
        )
        return

    if data == "adm:promo_add":
        context.user_data["admin_mode"] = "add_promo"
        await query.edit_message_text(
            "➕ Введите промокод и скидку в формате:\n"
            "<code>КОД | скидка%</code>\n\n"
            "Например: <code>SUMMER10 | 10</code>",
            parse_mode="HTML",
        )
        return

    if data.startswith("adm:promo_remove:"):
        promo_id = int(data.split(":")[-1])
        db.delete_promo_code(promo_id)
        promos = db.get_all_promo_codes()
        await query.edit_message_text(
            f"🎟 <b>Промокоды ({len(promos)})</b>\nНажмите на промокод, чтобы удалить.",
            parse_mode="HTML",
            reply_markup=promo_list_keyboard(),
        )
        return

    if data == "adm:price":
        items = db.get_price_list()
        text = (
            f"💰 <b>Прайс-лист ({len(items)})</b>\n"
            "Нажмите на позицию, чтобы удалить."
        )
        await query.edit_message_text(
            text, parse_mode="HTML", reply_markup=price_list_keyboard()
        )
        return

    if data == "adm:price_add":
        context.user_data["admin_mode"] = "add_price"
        await query.edit_message_text(
            "➕ Введите услугу и цену в формате:\n"
            "<code>Название | Цена</code>\n\n"
            "Например: <code>Замена аккумулятора | от 3500 ₽</code>",
            parse_mode="HTML",
        )
        return

    if data.startswith("adm:price_remove:"):
        item_id = int(data.split(":")[-1])
        db.delete_price_item(item_id)
        items = db.get_price_list()
        await query.edit_message_text(
            f"💰 <b>Прайс-лист ({len(items)})</b>\nНажмите на позицию, чтобы удалить.",
            parse_mode="HTML",
            reply_markup=price_list_keyboard(),
        )
        return

    if data == "adm:centers":
        centers = db.get_service_centers()
        text = (
            f"🏢 <b>Сервисные центры ({len(centers)})</b>\n"
            "Нажмите на адрес, чтобы удалить."
        )
        await query.edit_message_text(
            text, parse_mode="HTML", reply_markup=service_centers_keyboard()
        )
        return

    if data == "adm:centers_add":
        context.user_data["admin_mode"] = "add_center"
        await query.edit_message_text(
            "➕ Введите название и адрес в формате:\n"
            "<code>Название | Адрес</code>\n\n"
            "Например: <code>Центр на Ленина | г. Москва, ул. Ленина, 10</code>",
            parse_mode="HTML",
        )
        return

    if data.startswith("adm:centers_remove:"):
        center_id = int(data.split(":")[-1])
        db.delete_service_center(center_id)
        centers = db.get_service_centers()
        await query.edit_message_text(
            f"🏢 <b>Сервисные центры ({len(centers)})</b>\n"
            "Нажмите на адрес, чтобы удалить.",
            parse_mode="HTML",
            reply_markup=service_centers_keyboard(),
        )
        return


async def admin_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin_authenticated(update.effective_user.id):
        return

    mode = context.user_data.get("admin_mode")
    if mode == "answer_question":
        await admin_answer_question(update, context)
    elif mode == "add_slot":
        await admin_add_slot(update, context)
    elif mode == "add_promo":
        await admin_add_promo(update, context)
    elif mode == "add_price":
        await admin_add_price(update, context)
    elif mode == "add_center":
        await admin_add_center(update, context)


async def admin_answer_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q_id = context.user_data.get("answer_question_id")
    if not q_id:
        return

    answer = update.message.text.strip()
    question = db.get_question(q_id)
    if not question:
        await update.message.reply_text("Вопрос не найден.")
        context.user_data.pop("admin_mode", None)
        return

    db.answer_question(q_id, answer)

    try:
        await context.bot.send_message(
            chat_id=question["user_id"],
            text=(
                f"💬 <b>Ответ на ваш вопрос #{q_id}</b>\n\n"
                f"<i>Вопрос:</i> {question['text']}\n\n"
                f"<b>Ответ:</b> {answer}"
            ),
            parse_mode="HTML",
        )
    except Exception as e:
        logger.warning("Не удалось отправить ответ пользователю: %s", e)

    await update.message.reply_text(
        f"✅ Ответ на вопрос #{q_id} отправлен.",
        reply_markup=admin_menu_keyboard(),
    )
    context.user_data.pop("answer_question_id", None)
    context.user_data.pop("admin_mode", None)


async def admin_add_slot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    time_str = update.message.text.strip()
    if not re.match(r"^\d{1,2}:\d{2}$", time_str):
        await update.message.reply_text(
            "❌ Неверный формат. Введите время как ЧЧ:ММ (например, 13:00):"
        )
        return

    parts = time_str.split(":")
    time_str = f"{int(parts[0]):02d}:{parts[1]}"

    times = db.get_slot_times()
    if time_str in times:
        await update.message.reply_text(f"Слот {time_str} уже существует.")
    else:
        times.append(time_str)
        times.sort()
        db.set_slot_times(times)
        await update.message.reply_text(f"✅ Слот {time_str} добавлен.")

    context.user_data.pop("admin_mode", None)
    await update.message.reply_text(
        "🔧 Админ-панель", reply_markup=admin_menu_keyboard()
    )


async def admin_add_promo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    context.user_data.pop("admin_mode", None)

    if "|" not in text:
        await update.message.reply_text(
            "❌ Неверный формат. Нужно: КОД | скидка% (например, SUMMER10 | 10)",
            reply_markup=admin_menu_keyboard(),
        )
        return

    code_part, discount_part = text.split("|", 1)
    code = code_part.strip().upper()
    discount_part = discount_part.strip().replace("%", "")

    if not code or not discount_part.isdigit():
        await update.message.reply_text(
            "❌ Неверный формат. Нужно: КОД | скидка% (например, SUMMER10 | 10)",
            reply_markup=admin_menu_keyboard(),
        )
        return

    discount = int(discount_part)
    if not (1 <= discount <= 100):
        await update.message.reply_text(
            "❌ Скидка должна быть от 1 до 100%.",
            reply_markup=admin_menu_keyboard(),
        )
        return

    promo_id = db.create_promo_code(code, discount)
    if promo_id is None:
        await update.message.reply_text(
            f"❌ Промокод {code} уже существует.",
            reply_markup=admin_menu_keyboard(),
        )
    else:
        await update.message.reply_text(
            f"✅ Промокод {code} на -{discount}% добавлен.",
            reply_markup=admin_menu_keyboard(),
        )


async def admin_add_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    context.user_data.pop("admin_mode", None)

    if "|" not in text:
        await update.message.reply_text(
            "❌ Неверный формат. Нужно: Название | Цена "
            "(например, Замена аккумулятора | от 3500 ₽)",
            reply_markup=admin_menu_keyboard(),
        )
        return

    name_part, price_part = text.split("|", 1)
    name = name_part.strip()
    price = price_part.strip()

    if not name or not price:
        await update.message.reply_text(
            "❌ Неверный формат. Нужно: Название | Цена "
            "(например, Замена аккумулятора | от 3500 ₽)",
            reply_markup=admin_menu_keyboard(),
        )
        return

    db.add_price_item(name, price)
    await update.message.reply_text(
        f"✅ Добавлено в прайс-лист: {name} — {price}",
        reply_markup=admin_menu_keyboard(),
    )


async def admin_add_center(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    context.user_data.pop("admin_mode", None)

    if "|" not in text:
        await update.message.reply_text(
            "❌ Неверный формат. Нужно: Название | Адрес "
            "(например, Центр на Ленина | г. Москва, ул. Ленина, 10)",
            reply_markup=admin_menu_keyboard(),
        )
        return

    name_part, address_part = text.split("|", 1)
    name = name_part.strip()
    address = address_part.strip()

    if not name or not address:
        await update.message.reply_text(
            "❌ Неверный формат. Нужно: Название | Адрес "
            "(например, Центр на Ленина | г. Москва, ул. Ленина, 10)",
            reply_markup=admin_menu_keyboard(),
        )
        return

    db.add_service_center(name, address)
    await update.message.reply_text(
        f"✅ Добавлен сервисный центр: {name} — {address}",
        reply_markup=admin_menu_keyboard(),
    )
