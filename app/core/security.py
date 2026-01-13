# File: core/security.py
from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status # <--- Đã thêm Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

# Import biến SECURITY (Dictionary) thay vì settings object
from app.config.settings import SECURITY 
from app.models import schemas, user as user_model # <--- Đổi alias thành user_model để tránh trùng tên
from app.core.database import get_db

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
# Đổi tokenUrl thành đường dẫn thực tế của API login
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

# Sửa lỗi chính tả: virify -> verify
def verify_password(plain_password: str, hashed_password: str):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str):
    return pwd_context.hash(password)

# Hàm chung để tạo token
def create_token(data: dict, expires_delta: timedelta):
    to_encode = data.copy()
    expire = datetime.utcnow() + expires_delta
    to_encode.update({"exp": expire})
    # Truy cập Dictionary SECURITY bằng key string
    encoded_jwt = jwt.encode(to_encode, SECURITY["SECRET_KEY"], algorithm=SECURITY["ALGORITHM"])
    return encoded_jwt

def create_access_token(data: dict):
    return create_token(data, timedelta(minutes=SECURITY["ACCESS_TOKEN_EXPIRE_MINUTES"]))

def create_refresh_token(data: dict):
    # Lấy cấu hình ngày, mặc định 7 ngày
    days = SECURITY.get("REFRESH_TOKEN_EXPIRE_DAYS", 7) 
    return create_token(data, timedelta(days=days))

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    
    # 1. BYPASS AUTH (Nếu cấu hình tắt Auth -> Trả về User admin ảo để test nhanh)
    if SECURITY.get("AUTH_DISABLED", False):
        return user_model.User(
            id=1, 
            username="admin_test", 
            email="admin@test.com", 
            hashed_password="kb",
            is_active=True
        )

    # 2. Logic xác thực bình thường
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        # Giải mã token dùng key từ Dictionary
        payload = jwt.decode(token, SECURITY["SECRET_KEY"], algorithms=[SECURITY["ALGORITHM"]])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        token_data = schemas.TokenData(username=username)
    except JWTError:
        raise credentials_exception
        
    # Query database dùng user_model
    user = db.query(user_model.User).filter(user_model.User.username == token_data.username).first()
    if user is None:
        raise credentials_exception
    return user