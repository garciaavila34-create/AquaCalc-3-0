"""Contraseñas: PBKDF2-HMAC-SHA256 con sal aleatoria; nunca texto plano."""
from __future__ import annotations
import hashlib
import hmac
import re
import secrets

ITERACIONES = 600_000
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def validar_email(email: str) -> str:
    normalizado = email.strip().lower()
    if len(normalizado) > 254 or not EMAIL_RE.fullmatch(normalizado):
        raise ValueError("Introduce un correo electrónico válido.")
    return normalizado


def validar_password(password: str) -> None:
    if len(password) < 10 or len(password) > 128:
        raise ValueError("La contraseña debe tener entre 10 y 128 caracteres.")


def hash_password(password: str) -> str:
    validar_password(password)
    sal = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), sal, ITERACIONES)
    return f"pbkdf2_sha256${ITERACIONES}${sal.hex()}${digest.hex()}"


def verificar_password(password: str, almacenada: str) -> bool:
    try:
        algoritmo, iteraciones, sal_hex, hash_hex = almacenada.split("$")
        if algoritmo != "pbkdf2_sha256":
            return False
        num = int(iteraciones)
        if num < 100_000 or num > 2_000_000:
            return False
        real = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(sal_hex), num)
        return hmac.compare_digest(real, bytes.fromhex(hash_hex))
    except (ValueError, TypeError):
        return False
