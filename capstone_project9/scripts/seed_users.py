import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import Base, SessionLocal, engine, session_scope
from app.db.models import UserRow
from app.security import hash_password


def validate_passwords(admin_password: str, viewer_password: str) -> None:
    for password in (admin_password, viewer_password):
        if not 12 <= len(password) <= 1024 or not password.strip() or password.startswith('replace-with-'):
            raise ValueError('Set two private demo passwords of 12 to 1024 characters locally.')
    if admin_password == viewer_password:
        raise ValueError('The admin and viewer passwords must be different.')


def seed_users(session: Session, admin_password: str, viewer_password: str) -> tuple[int, int]:
    validate_passwords(admin_password, viewer_password)
    created = 0
    for username, role, password in [('admin', 'admin', admin_password), ('viewer', 'viewer', viewer_password)]:
        existing = session.scalar(select(UserRow).where(UserRow.username == username))
        if existing is None:
            session.add(UserRow(username=username, hashed_password=hash_password(password), role=role, is_active=True))
            created += 1
    return created, 2 - created


def main() -> None:
    admin_password = os.getenv('DEMO_ADMIN_PASSWORD', '')
    viewer_password = os.getenv('DEMO_VIEWER_PASSWORD', '')
    try:
        validate_passwords(admin_password, viewer_password)
    except ValueError as error:
        raise SystemExit(str(error)) from None
    Base.metadata.create_all(bind=engine)
    with session_scope(SessionLocal) as session:
        created, skipped = seed_users(session, admin_password, viewer_password)
    print(f'Created: {created}; skipped: {skipped}')


if __name__ == '__main__':
    main()