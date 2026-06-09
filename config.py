import os

from dotenv import load_dotenv


load_dotenv()


class Config:
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "dev-secret-key")
    JWT_COOKIE_NAME = "frame_inventory_token"
    JWT_ALGORITHM = "HS256"
    JWT_EXPIRES_HOURS = int(os.getenv("JWT_EXPIRES_HOURS", "8"))
    DATABASE_URL = os.getenv(
        "DATABASE_URL",
        "postgresql://postgres:password@76.250.187.155:8765/test",
    )
    DB_CONNECT_TIMEOUT = int(os.getenv("DB_CONNECT_TIMEOUT", "5"))
    DB_CONNECT_RETRIES = int(os.getenv("DB_CONNECT_RETRIES", "2"))
    LOW_STOCK_LIMIT = int(os.getenv("LOW_STOCK_LIMIT", "5"))
    BOOTSTRAP_ORG_NAME = os.getenv("BOOTSTRAP_ORG_NAME", "Default Organization")
    BOOTSTRAP_ADMIN_EMAIL = os.getenv("BOOTSTRAP_ADMIN_EMAIL", "admin@example.com")
    BOOTSTRAP_ADMIN_PASSWORD = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "admin123")
