from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import TOKEN_TTL_DAYS
from .database import get_db
from .models import AuthToken, User

_bearer_scheme = HTTPBearer(auto_error=False)

_SCRYPT_N = 16384
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_MAXMEM = 32 * 1024 * 1024


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        maxmem=_SCRYPT_MAXMEM,
    )
    return f"scrypt${salt.hex()}${derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, salt_hex, hash_hex = stored_hash.split("$", 2)
        if scheme != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
    except ValueError:
        return False

    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        maxmem=_SCRYPT_MAXMEM,
    )
    return hmac.compare_digest(derived, expected)


def generate_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_auth_token(
    db: Session, user_id: int, ttl_days: int = TOKEN_TTL_DAYS
) -> str:
    raw_token = generate_token()
    now = datetime.now(timezone.utc)
    auth_token = AuthToken(
        user_id=user_id,
        token_hash=hash_token(raw_token),
        created_at=now,
        expires_at=now + timedelta(days=ttl_days),
    )
    db.add(auth_token)
    db.commit()
    return raw_token


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def authenticate_token_value(db: Session, raw_token: str | None) -> User:
    if not raw_token:
        raise HTTPException(
            status_code=401, detail="Missing or invalid Authorization header."
        )

    token_hash = hash_token(raw_token)
    auth_token = (
        db.query(AuthToken).filter(AuthToken.token_hash == token_hash).first()
    )
    if auth_token is None:
        raise HTTPException(status_code=401, detail="Invalid token.")

    if _as_utc(auth_token.expires_at) <= datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Token expired.")

    user = db.query(User).filter(User.id == auth_token.user_id).first()
    if user is None:
        raise HTTPException(status_code=401, detail="User not found.")

    return user


def authenticate_bearer_header(db: Session, auth_header: str | None) -> User:
    if not auth_header:
        raise HTTPException(
            status_code=401, detail="Missing or invalid Authorization header."
        )
    parts = auth_header.strip().split()
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
        raise HTTPException(
            status_code=401, detail="Missing or invalid Authorization header."
        )
    return authenticate_token_value(db, parts[1])


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        raise HTTPException(
            status_code=401, detail="Missing or invalid Authorization header."
        )
    return authenticate_token_value(db, credentials.credentials)
