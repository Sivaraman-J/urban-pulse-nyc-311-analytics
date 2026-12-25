import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

# Project root directory
PROJECT_DIR = Path(__file__).resolve().parents[1]

# Load environment variables
load_dotenv(PROJECT_DIR / ".env")


def get_engine():

    db_url = URL.create(
        drivername="mysql+pymysql",
        username=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        database=os.getenv("DB_NAME")
    )

    engine = create_engine(
        db_url,
        pool_pre_ping=True
    )

    return engine