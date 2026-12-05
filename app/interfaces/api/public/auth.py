from fastapi import APIRouter, Depends, HTTPException, status, Body
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from jose import JWTError, jwt

from app.infrastructure.db.session import get_db
from app.infrastructure import security
from app.application.platform import auth_service
from app.interfaces.api.schemas import account as schemas
from app.infrastructure.db import user as user_model
from app.infrastructure.config import get_settings

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)

@router.post("/signup", response_model=schemas.UserResponse)
def signup(user: schemas.UserCreate, db: Session = Depends(get_db)):
    return auth_service.create_user(db=db, user=user)

@router.post("/login", response_model=schemas.Token)
def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = auth_service.authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = security.create_access_token(data={"sub": user.username})
    refresh_token = security.create_refresh_token(data={"sub": user.username})
    
    return {
        "access_token": access_token, 
        "refresh_token": refresh_token, 
        "token_type": "bearer"
    }

@router.post("/refresh", response_model=schemas.Token)
def refresh_token(refresh_token: str = Body(..., embed=True)):
    """
    API dùng Refresh Token để lấy cặp Access/Refresh Token mới
    """
    try:
        # Giải mã token (Dùng SECURITY dict đúng cú pháp)
        settings = get_settings()
        payload = jwt.decode(refresh_token, settings.security_secret_key, algorithms=[settings.security_algorithm])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Invalid token")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

    # Tạo cặp token mới (Refresh Token Rotation)
    new_access_token = security.create_access_token(data={"sub": username})
    new_refresh_token = security.create_refresh_token(data={"sub": username})

    return {
        "access_token": new_access_token, 
        "refresh_token": new_refresh_token, 
        "token_type": "bearer"
    }

@router.get("/me", response_model=schemas.UserResponse)
def read_users_me(current_user: user_model.User = Depends(security.get_current_user)):
    return current_user
