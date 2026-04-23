"""
Finance Guru - Configuration
"""
import os
from dotenv import load_dotenv

load_dotenv()

# OpenRouter API
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

# Directories
INPUT_DIR = os.getenv("INPUT_DIR", "/data/input")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "/data/output")
REPORTS_DIR = os.path.join(OUTPUT_DIR, "reports")

# Privacy
PRIVACY_MODE = os.getenv("PRIVACY_MODE", "true").lower() == "true"

# Server
PORT = int(os.getenv("PORT", "8080"))

# Categories for classification
CATEGORIES = [
    "Housing",
    "Groceries",
    "Transport",
    "Entertainment",
    "Subscriptions",
    "Health",
    "Shopping",
    "Restaurant",
    "Insurance",
    "Salary/Income",
    "Transfer",
    "Savings/Investments",
    "Education",
    "Other"
]
