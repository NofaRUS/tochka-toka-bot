import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
try:
    ADMIN_CHAT_ID = int(os.getenv("ADMIN_CHAT_ID", "0") or "0")
except ValueError:
    ADMIN_CHAT_ID = 0
ADMIN_PASSWORD = "AdminTok2026"
PROXY_URL = os.getenv("PROXY_URL", "")  # socks5://127.0.0.1:1080 или http://...

WORKSHOP_NAME = "Точка тока"
WORKSHOP_DESCRIPTION = (
    "Мастерская электротранспорта «Точка тока»\n"
    "Ремонт и обслуживание электросамокатов, электровелосипедов и другого электротранспорта."
)

DEFAULT_WORKING_DAYS = [0, 1, 2, 3, 4]  # Пн–Пт
DEFAULT_SLOTS_PER_DAY = 6
DEFAULT_SLOT_TIMES = ["10:00", "11:00", "12:00", "14:00", "15:00", "16:00"]
CALENDAR_DAYS_AHEAD = 30

DAY_NAMES = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
DAY_NAMES_FULL = [
    "Понедельник", "Вторник", "Среда", "Четверг",
    "Пятница", "Суббота", "Воскресенье",
]
