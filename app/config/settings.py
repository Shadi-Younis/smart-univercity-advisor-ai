import os
from urllib.parse import urlparse

from dotenv import load_dotenv


load_dotenv()


def get_database_url() -> str:
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError("DATABASE_URL environment variable is required")

    parsed_url = urlparse(database_url)
    if parsed_url.scheme not in {"postgresql", "postgres"}:
        raise RuntimeError("DATABASE_URL must use the postgresql:// scheme")

    if not parsed_url.hostname or not parsed_url.path.strip("/"):
        raise RuntimeError("DATABASE_URL must include a host and database name")

    return database_url
