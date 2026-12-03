from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_user, unauthorized
from app.db.database import get_session
from app.db.models import UserRow
from app.repositories.user_repository import UserRepository
from app.schemas import LoginRequest, TokenResponse, UserResponse
from app.security import DUMMY_HASH, create_access_token, verify_password

router = APIRouter(prefix='/auth', tags=['authentication'])


@router.post('/login', response_model=TokenResponse)
def login(credentials: LoginRequest, session: Session = Depends(get_session, scope='function')):
    user = UserRepository(session).get_by_username(credentials.username)
    valid_password = verify_password(credentials.password, user.hashed_password if user else DUMMY_HASH)
    if user is None or not valid_password or not user.is_active:
        raise unauthorized()
    return TokenResponse(access_token=create_access_token(user.id))


@router.get('/me', response_model=UserResponse)
def profile(user: UserRow = Depends(get_current_user)):
    return user