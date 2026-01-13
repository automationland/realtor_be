from pydantic import BaseModel, Field, EmailStr
from typing import Optional

# Token Models
class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str


class TokenData(BaseModel):
    username: Optional[str] = None


# User Models
class UserBase(BaseModel):
    username: str = Field(..., min_length=3, description="Unique username")
    # Email is required for registration
    email: EmailStr = Field(..., description="User email address")
    full_name: Optional[str] = Field(None, description="Optional full name")


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, description="Plain text password (will be hashed)")


class UserResponse(UserBase):
    id: int
    is_active: bool = True

    class Config:
        # Pydantic V2 uses 'from_attributes' instead of 'orm_mode'
        from_attributes = True