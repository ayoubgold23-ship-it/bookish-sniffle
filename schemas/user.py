from datetime import datetime
from pydantic import BaseModel, EmailStr


class UserCreate(BaseModel):
    email: EmailStr
    password: str


class UserRead(BaseModel):
    id: int
    email: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class AlertCreate(BaseModel):
    name: str
    keyword: str | None = None
    filters: dict = {}


class AlertRead(BaseModel):
    id: int
    name: str
    keyword: str | None = None
    filters: dict
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}
