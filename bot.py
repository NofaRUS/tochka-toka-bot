import logging

from telegram import Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ConversationHandler,
    MessageHandler,
    filters,
)

import database as db
from config import BOT_TOKEN, PROXY_URL
from handlers.admin import (
    ADMIN_PASSWORD_INPUT,
    admin_callback,
    admin_entry,
    admin_password_check,
    admin_text_input,
)
from handlers.user import (
    ASK_QUESTION,
    BOOK_DATE,
    BOOK_DEVICE,
    BOOK_NAME,
    BOOK_PHONE,
    BOOK_PROMO,
    BOOK_TIME,
    book_date_callback,
    book_device,
    book_name,
    book_phone,
    book_promo,
    book_time_callback,
    cancel_conversation,
    receive_question,
    show_calendar,
    show_my_appointments,
    show_price_list,
    show_service_centers,
    start,
    start_booking,
    start_question,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


def main():
    if not BOT_TOKEN:
        raise SystemExit(
            "Укажите BOT_TOKEN в файле .env\n"
            "Пример: BOT_TOKEN=123456:ABC-DEF..."
        )

    db.init_db()

    builder = Application.builder().token(BOT_TOKEN)
    if PROXY_URL:
        builder = builder.proxy(PROXY_URL).get_updates_proxy(PROXY_URL)
        logger.info("Используется прокси: %s", PROXY_URL)

    app = builder.build()

    booking_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^📝 Записаться$"), start_booking)],
        states={
            BOOK_DATE: [CallbackQueryHandler(book_date_callback, pattern=r"^book:")],
            BOOK_TIME: [CallbackQueryHandler(book_time_callback, pattern=r"^book:")],
            BOOK_DEVICE: [MessageHandler(filters.TEXT & ~filters.COMMAND, book_device)],
            BOOK_PROMO: [MessageHandler(filters.TEXT & ~filters.COMMAND, book_promo)],
            BOOK_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, book_name)],
            BOOK_PHONE: [
                MessageHandler(filters.CONTACT, book_phone),
                MessageHandler(filters.TEXT & ~filters.COMMAND, book_phone),
            ],
        },
        fallbacks=[
            MessageHandler(filters.Regex("^❌ Отмена$"), cancel_conversation),
            CommandHandler("cancel", cancel_conversation),
        ],
        per_message=False,
    )

    question_conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^❓ Задать вопрос$"), start_question)],
        states={
            ASK_QUESTION: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_question)
            ],
        },
        fallbacks=[
            MessageHandler(filters.Regex("^❌ Отмена$"), cancel_conversation),
            CommandHandler("cancel", cancel_conversation),
        ],
    )

    admin_conv = ConversationHandler(
        entry_points=[
            CommandHandler("admin", admin_entry),
            MessageHandler(filters.Regex("^🔧 Админ-панель$"), admin_entry),
        ],
        states={
            ADMIN_PASSWORD_INPUT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, admin_password_check)
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel_conversation)],
        per_message=False,
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(booking_conv)
    app.add_handler(question_conv)
    app.add_handler(admin_conv)

    app.add_handler(MessageHandler(filters.Regex("^📅 Календарь$"), show_calendar))
    app.add_handler(MessageHandler(filters.Regex("^💰 Прайс-лист$"), show_price_list))
    app.add_handler(
        MessageHandler(filters.Regex("^🏢 Сервисные центры$"), show_service_centers)
    )
    app.add_handler(MessageHandler(filters.Regex("^📋 Мои записи$"), show_my_appointments))

    app.add_handler(CallbackQueryHandler(admin_callback, pattern=r"^(adm:|resched:)"))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, admin_text_input)
    )

    logger.info("Бот «Точка тока» запущен")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    import asyncio
    import sys

    if sys.version_info >= (3, 10):
        try:
            asyncio.get_event_loop()
        except RuntimeError:
            asyncio.set_event_loop(asyncio.new_event_loop())
    main()
