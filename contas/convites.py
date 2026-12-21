import hashlib
import secrets
from datetime import timedelta

VALIDADE_CONVITE = timedelta(days=7)


def novo_token() -> tuple[str, str]:
    """Token para o link (só é mostrado uma vez) e o seu hash, que é o que fica guardado."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
