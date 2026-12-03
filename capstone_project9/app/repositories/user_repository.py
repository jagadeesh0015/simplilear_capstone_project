from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import UserRow


class UserRepository:
    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, user_id: int) -> UserRow | None:
        return self.session.get(UserRow, user_id)

    def get_by_username(self, username: str) -> UserRow | None:
        return self.session.scalar(select(UserRow).where(UserRow.username == username))