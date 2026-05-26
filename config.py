import os
from pathlib import Path

BASE_DIR = Path(__file__).parent
DB_PATH = str(BASE_DIR / "data" / "expenses.db")
UPLOAD_DIR = str(BASE_DIR / "uploads")
EXPORT_DIR = str(BASE_DIR / "exports")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

APP_NAME = "AI Expense Tracker"
APP_VERSION = "1.0.0"

CURRENCY_SYMBOLS = {
    "INR": "₹", "USD": "$", "EUR": "€", "GBP": "£",
    "JPY": "¥", "AUD": "A$", "CAD": "C$", "SGD": "S$"
}

PAYMENT_METHODS = [
    "Cash", "Credit Card", "Debit Card", "UPI",
    "Net Banking", "Wallet", "Cheque", "Other"
]

RECURRING_PERIODS = ["Daily", "Weekly", "Monthly", "Quarterly", "Yearly"]

DEFAULT_CATEGORIES = [
    ("Food & Dining",   "#FF6B6B", "🍔"),
    ("Groceries",       "#81ECEC", "🛒"),
    ("Transportation",  "#4ECDC4", "🚗"),
    ("Shopping",        "#FF8C42", "🛍️"),
    ("Entertainment",   "#6C5CE7", "🎭"),
    ("Healthcare",      "#00B894", "💊"),
    ("Utilities",       "#FDCB6E", "⚡"),
    ("Education",       "#0984E3", "📚"),
    ("Travel",          "#E17055", "✈️"),
    ("Housing",         "#55EFC4", "🏠"),
    ("Personal Care",   "#FD79A8", "💄"),
    ("Insurance",       "#74B9FF", "🛡️"),
    ("Subscriptions",   "#A29BFE", "📱"),
    ("Investments",     "#27AE60", "📈"),
    ("Others",          "#B2BEC3", "📦"),
]

INCOME_SOURCES = [
    "Salary", "Freelance", "Business", "Investment",
    "Rental", "Gift", "Bonus", "Refund", "Other"
]
