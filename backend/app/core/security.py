"""
Security utilities: JWT tokens, password hashing, Google token encryption.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from cryptography.fernet import Fernet
import base64
import hashlib
import json

from app.core.config import settings

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=12)

# Fernet encryption for Google OAuth tokens
_key = hashlib.sha256(settings.ENCRYPTION_KEY.encode()).digest()
_fernet_key = base64.urlsafe_b64encode(_key)
fernet = Fernet(_fernet_key)


# ── Password ──────────────────────────────────────────────

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


# ── JWT ───────────────────────────────────────────────────

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except JWTError:
        return None


# ── Token Encryption (for Google OAuth tokens) ───────────

def encrypt_tokens(tokens: dict) -> str:
    """Encrypt OAuth tokens for safe DB storage."""
    return fernet.encrypt(json.dumps(tokens).encode()).decode()


def decrypt_tokens(encrypted: str) -> dict:
    """Decrypt OAuth tokens from DB."""
    return json.loads(fernet.decrypt(encrypted.encode()).decode())
