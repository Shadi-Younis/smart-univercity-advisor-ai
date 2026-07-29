import os
from urllib.parse import urlparse

from dotenv import load_dotenv


load_dotenv()

MIN_JWT_SECRET_LENGTH = 32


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


def get_gemini_api_key() -> str:
    """Return the configured Gemini API key."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is required")

    placeholders = {"your_gemini_api_key_here", "PASTE_REAL_GEMINI_API_KEY_HERE"}
    if api_key in placeholders:
        raise RuntimeError("GEMINI_API_KEY environment variable contains a placeholder")

    return api_key


def get_gemini_model() -> str:
    """Return the explicitly configured Gemini model name."""
    model = os.getenv("GEMINI_MODEL", "").strip()
    if not model:
        raise RuntimeError("GEMINI_MODEL environment variable is required")

    return model


def get_jwt_secret() -> str:
    """Return the configured JWT signing secret."""
    jwt_secret = os.getenv("JWT_SECRET", "").strip()
    if not jwt_secret:
        raise RuntimeError("JWT_SECRET environment variable is required")

    placeholders = {"change_me", "changeme", "your_jwt_secret_here", "secret"}
    if jwt_secret.lower() in placeholders:
        raise RuntimeError("JWT_SECRET environment variable contains a placeholder")

    # HS256 derives a SHA-256 HMAC key from this secret, so anything shorter
    # than the 32-byte digest size weakens the signature. PyJWT warns about it
    # on every encode and decode; rejecting it here fails loudly at startup
    # instead of leaking a warning into the logs on every request.
    if len(jwt_secret) < MIN_JWT_SECRET_LENGTH:
        raise RuntimeError(
            f"JWT_SECRET must be at least {MIN_JWT_SECRET_LENGTH} characters"
        )

    return jwt_secret
