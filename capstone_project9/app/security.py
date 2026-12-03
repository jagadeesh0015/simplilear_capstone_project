from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.config import ACCESS_TOKEN_MINUTES, JWT_ALGORITHM, JWT_SECRET_KEY

password_hasher = PasswordHash.recommended()
DUMMY_HASH = password_hasher.hash('netpulse-dummy-verification-value')


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password, password_hash)
    except Exception:
        password_hasher.verify(password, DUMMY_HASH)
        return False


def create_access_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {'sub': str(user_id), 'iat': now, 'exp': now + timedelta(minutes=ACCESS_TOKEN_MINUTES)},
        JWT_SECRET_KEY, algorithm=JWT_ALGORITHM,
    )


def decode_access_token(token: str) -> int:
    payload = jwt.decode(
        token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM],
        options={'require': ['sub', 'iat', 'exp']},
    )
    subject = payload['sub']
    if not isinstance(subject, str) or not subject.isascii() or not subject.isdecimal() or len(subject) > 19:
        raise jwt.InvalidTokenError('Invalid subject')
    user_id = int(subject)
    if user_id < 1 or user_id > 9223372036854775807:
        raise jwt.InvalidTokenError('Invalid subject')
    return user_id