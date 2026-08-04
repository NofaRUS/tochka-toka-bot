from datetime import date, datetime

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup

from config import DAY_NAMES, DAY_NAMES_FULL
import database as db


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            ["📅 Календарь", "📝 Записаться"],
            ["💰 Прайс-лист", "📋 Мои записи"],
            ["🏢 Сервисные центры", "❓ Задать вопрос"],
            ["🔧 Админ-панель"],
        ],
        resize_keyboard=True,
    )


def cancel_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup([["❌ Отмена"]], resize_keyboard=True)


def promo_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [["⏭ Пропустить"], ["❌ Отмена"]], resize_keyboard=True
    )


def phone_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [[KeyboardButton("📱 Отправить телефон", request_contact=True)], ["❌ Отмена"]],
        resize_keyboard=True,
    )


def admin_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🆕 Новые записи", callback_data="adm:pending"),
            InlineKeyboardButton("📋 Записи", callback_data="adm:appointments"),
        ],
        [
            InlineKeyboardButton("❓ Вопросы", callback_data="adm:questions"),
            InlineKeyboardButton("📅 Рабочие дни", callback_data="adm:workdays"),
        ],
        [
            InlineKeyboardButton("⏰ Слоты записи", callback_data="adm:slots"),
            InlineKeyboardButton("📊 Календарь", callback_data="adm:calendar"),
        ],
        [
            InlineKeyboardButton("🎟 Промокоды", callback_data="adm:promo"),
            InlineKeyboardButton("💰 Прайс-лист", callback_data="adm:price"),
        ],
        [InlineKeyboardButton("🏢 Сервисные центры", callback_data="adm:centers")],
        [InlineKeyboardButton("🚪 Выйти", callback_data="adm:logout")],
    ])


def working_days_keyboard() -> InlineKeyboardMarkup:
    working = set(db.get_working_days())
    buttons = []
    for i, name in enumerate(DAY_NAMES):
        mark = "✅" if i in working else "⬜"
        buttons.append(
            InlineKeyboardButton(f"{mark} {name}", callback_data=f"adm:wd:{i}")
        )
    rows = [buttons[i:i + 4] for i in range(0, len(buttons), 4)]
    rows.append([InlineKeyboardButton("◀️ Назад", callback_data="adm:back")])
    return InlineKeyboardMarkup(rows)


def slots_keyboard() -> InlineKeyboardMarkup:
    times = db.get_slot_times()
    buttons = [
        InlineKeyboardButton(f"🕐 {t}", callback_data=f"adm:slot_info:{t}")
        for t in times
    ]
    rows = [buttons[i:i + 3] for i in range(0, len(buttons), 3)]
    rows.append([
        InlineKeyboardButton("➕ Добавить", callback_data="adm:slot_add"),
        InlineKeyboardButton("➖ Удалить", callback_data="adm:slot_del"),
    ])
    rows.append([InlineKeyboardButton("◀️ Назад", callback_data="adm:back")])
    return InlineKeyboardMarkup(rows)


def slot_delete_keyboard() -> InlineKeyboardMarkup:
    times = db.get_slot_times()
    buttons = [
        InlineKeyboardButton(t, callback_data=f"adm:slot_remove:{t}")
        for t in times
    ]
    rows = [buttons[i:i + 3] for i in range(0, len(buttons), 3)]
    rows.append([InlineKeyboardButton("◀️ Назад", callback_data="adm:slots")])
    return InlineKeyboardMarkup(rows)


def promo_list_keyboard() -> InlineKeyboardMarkup:
    promos = db.get_all_promo_codes()
    buttons = []
    for p in promos:
        buttons.append([
            InlineKeyboardButton(
                f"🎟 {p['code']} (-{p['discount_percent']}%)  🗑",
                callback_data=f"adm:promo_remove:{p['id']}",
            )
        ])
    buttons.append([
        InlineKeyboardButton("➕ Добавить промокод", callback_data="adm:promo_add")
    ])
    buttons.append([InlineKeyboardButton("◀️ Назад", callback_data="adm:back")])
    return InlineKeyboardMarkup(buttons)


def price_list_keyboard() -> InlineKeyboardMarkup:
    items = db.get_price_list()
    buttons = []
    for item in items:
        buttons.append([
            InlineKeyboardButton(
                f"{item['name']} — {item['price']}  🗑",
                callback_data=f"adm:price_remove:{item['id']}",
            )
        ])
    buttons.append([
        InlineKeyboardButton("➕ Добавить услугу", callback_data="adm:price_add")
    ])
    buttons.append([InlineKeyboardButton("◀️ Назад", callback_data="adm:back")])
    return InlineKeyboardMarkup(buttons)


def service_centers_keyboard() -> InlineKeyboardMarkup:
    centers = db.get_service_centers()
    buttons = []
    for c in centers:
        buttons.append([
            InlineKeyboardButton(
                f"📍 {c['name']}  🗑",
                callback_data=f"adm:centers_remove:{c['id']}",
            )
        ])
    buttons.append([
        InlineKeyboardButton("➕ Добавить адрес", callback_data="adm:centers_add")
    ])
    buttons.append([InlineKeyboardButton("◀️ Назад", callback_data="adm:back")])
    return InlineKeyboardMarkup(buttons)


def date_picker_keyboard(
    prefix: str, days_ahead: int = 30, show_all_working: bool = False
) -> InlineKeyboardMarkup:
    summary = db.get_calendar_summary(days_ahead)
    buttons = []
    for day in summary:
        if not show_all_working and day["free_slots"] == 0:
            continue
        d = date.fromisoformat(day["date"])
        if show_all_working:
            label = f"{DAY_NAMES[d.weekday()]} {d.strftime('%d.%m')}"
        else:
            label = (
                f"{DAY_NAMES[d.weekday()]} {d.strftime('%d.%m')} "
                f"({day['free_slots']})"
            )
        buttons.append(
            InlineKeyboardButton(label, callback_data=f"{prefix}:date:{day['date']}")
        )
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    rows.append([InlineKeyboardButton("❌ Отмена", callback_data=f"{prefix}:cancel")])
    return InlineKeyboardMarkup(rows)


def time_picker_keyboard(
    prefix: str, appointment_date: str, exclude_apt_id: int | None = None
) -> InlineKeyboardMarkup:
    booked = db.get_booked_slots(appointment_date, exclude_id=exclude_apt_id)
    slots = [t for t in db.get_slot_times() if t not in booked]
    buttons = [
        InlineKeyboardButton(t, callback_data=f"{prefix}:time:{appointment_date}|{t}")
        for t in slots
    ]
    rows = [buttons[i:i + 3] for i in range(0, len(buttons), 3)]
    rows.append([
        InlineKeyboardButton("◀️ Назад", callback_data=f"{prefix}:back_date"),
        InlineKeyboardButton("❌ Отмена", callback_data=f"{prefix}:cancel"),
    ])
    return InlineKeyboardMarkup(rows)


def confirm_booking_keyboard(date_str: str, time_slot: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "✅ Подтвердить",
                callback_data=f"book:confirm:{date_str}|{time_slot}",
            ),
            InlineKeyboardButton("❌ Отмена", callback_data="book:cancel"),
        ]
    ])


def appointments_list_keyboard(appointments: list[dict]) -> InlineKeyboardMarkup:
    buttons = []
    for apt in appointments:
        d = date.fromisoformat(apt["appointment_date"])
        label = (
            f"#{apt['id']} {d.strftime('%d.%m')} {apt['time_slot']} — "
            f"{apt['full_name']}"
        )
        buttons.append([
            InlineKeyboardButton(label, callback_data=f"adm:apt:{apt['id']}")
        ])
    if not buttons:
        buttons.append([
            InlineKeyboardButton("Нет активных записей", callback_data="adm:noop")
        ])
    buttons.append([InlineKeyboardButton("◀️ Назад", callback_data="adm:back")])
    return InlineKeyboardMarkup(buttons)


def pending_appointments_keyboard(appointments: list[dict]) -> InlineKeyboardMarkup:
    buttons = []
    for apt in appointments:
        d = date.fromisoformat(apt["appointment_date"])
        label = (
            f"🆕 #{apt['id']} {d.strftime('%d.%m')} {apt['time_slot']} — "
            f"{apt['full_name']}"
        )
        buttons.append([
            InlineKeyboardButton(label, callback_data=f"adm:pending_apt:{apt['id']}")
        ])
    if not buttons:
        buttons.append([
            InlineKeyboardButton("Нет новых записей", callback_data="adm:noop")
        ])
    buttons.append([InlineKeyboardButton("◀️ Назад", callback_data="adm:back")])
    return InlineKeyboardMarkup(buttons)


def pending_appointment_keyboard(apt_id: int) -> InlineKeyboardMarkup:
    """Кнопки подтверждения/отклонения для уведомления в админ-чат."""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Подтвердить", callback_data=f"adm:confirm_apt:{apt_id}"),
            InlineKeyboardButton("❌ Отклонить", callback_data=f"adm:reject_apt:{apt_id}"),
        ],
    ])


def pending_appointment_detail_keyboard(apt_id: int) -> InlineKeyboardMarkup:
    """То же самое, но с кнопкой возврата — для просмотра из админ-панели."""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Подтвердить", callback_data=f"adm:confirm_apt:{apt_id}"),
            InlineKeyboardButton("❌ Отклонить", callback_data=f"adm:reject_apt:{apt_id}"),
        ],
        [InlineKeyboardButton("◀️ Назад", callback_data="adm:pending")],
    ])


def appointment_actions_keyboard(apt_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔄 Перенести", callback_data=f"adm:resched:{apt_id}")],
        [InlineKeyboardButton("🗑 Отменить", callback_data=f"adm:cancel_apt:{apt_id}")],
        [InlineKeyboardButton("◀️ Назад", callback_data="adm:appointments")],
    ])


def questions_list_keyboard(questions: list[dict]) -> InlineKeyboardMarkup:
    buttons = []
    for q in questions:
        preview = q["text"][:30] + ("…" if len(q["text"]) > 30 else "")
        label = f"#{q['id']} {q['full_name']}: {preview}"
        buttons.append([
            InlineKeyboardButton(label, callback_data=f"adm:q:{q['id']}")
        ])
    if not buttons:
        buttons.append([
            InlineKeyboardButton("Нет вопросов", callback_data="adm:noop")
        ])
    buttons.append([InlineKeyboardButton("◀️ Назад", callback_data="adm:back")])
    return InlineKeyboardMarkup(buttons)


STATUS_RU = {
    "active": "Активна",
    "pending": "Ожидает подтверждения",
    "cancelled": "Отменена",
    "rejected": "Отклонена",
    "inactive": "Неактивна",
}


def format_status_ru(status: str) -> str:
    return STATUS_RU.get(status, status)


def format_date_ru(date_str: str) -> str:
    d = date.fromisoformat(date_str)
    return f"{DAY_NAMES_FULL[d.weekday()]}, {d.strftime('%d.%m.%Y')}"


def format_appointment(apt: dict) -> str:
    lines = [
        f"📋 Запись #{apt['id']}",
        f"👤 {apt['full_name']}",
        f"📱 {apt['phone']}",
        f"📅 {format_date_ru(apt['appointment_date'])}",
        f"🕐 {apt['time_slot']}",
    ]
    if apt.get("device"):
        lines.append(f"🔧 Что ремонтируем: {apt['device']}")
    if apt.get("promo_code"):
        lines.append(
            f"🎟 Промокод: {apt['promo_code']} (-{apt['discount_percent']}%)"
        )
    lines.append(f"📌 Статус: {format_status_ru(apt['status'])}")
    return "\n".join(lines)


def format_price_list_text() -> str:
    items = db.get_price_list()
    if not items:
        return "💰 <b>Прайс-лист</b>\n\nПрайс-лист пока не заполнен."

    lines = ["💰 <b>Прайс-лист</b>\n"]
    for item in items:
        lines.append(f"• {item['name']} — {item['price']}")
    lines.append(
        "\n<i>Точная стоимость определяется после диагностики.</i>"
    )
    return "\n".join(lines)


def format_service_centers_text() -> str:
    centers = db.get_service_centers()
    if not centers:
        return "🏢 <b>Сервисные центры</b>\n\nАдреса пока не добавлены."

    lines = ["🏢 <b>Наши сервисные центры</b>\n"]
    for c in centers:
        lines.append(f"📍 <b>{c['name']}</b>\n{c['address']}\n")
    return "\n".join(lines).strip()


def format_calendar_text() -> str:
    summary = db.get_calendar_summary()
    if not summary:
        return "📅 Нет доступных рабочих дней в календаре."

    lines = ["📅 <b>Календарь записей</b>\n"]
    for day in summary[:14]:
        d = date.fromisoformat(day["date"])
        status = "🟢" if day["free_slots"] > 0 else "🔴"
        lines.append(
            f"{status} <b>{DAY_NAMES[d.weekday()]} {d.strftime('%d.%m')}</b> — "
            f"свободно {day['free_slots']}/{day['total_slots']}"
        )
        if day["booked_slots"]:
            lines.append(f"   занято: {', '.join(day['booked_slots'])}")
    if len(summary) > 14:
        lines.append(f"\n… и ещё {len(summary) - 14} дней")
    return "\n".join(lines)
