from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=180)
    password: str = Field(..., min_length=1, max_length=200)
    expected_role: Optional[Literal["admin", "faculty"]] = None


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    role: Literal["admin", "faculty"]
    faculty_id: Optional[int] = None
    faculty_name: Optional[str] = None
    department_name: Optional[str] = None
    is_active: bool
    last_login_at: Optional[datetime] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead


class FacultyAccountProvisionRequest(BaseModel):
    password: str = Field(..., min_length=6, max_length=128)
    is_active: bool = True


class FacultyAccountStatusRead(BaseModel):
    faculty_id: int
    has_account: bool
    email: str
    is_active: Optional[bool] = None
    last_login_at: Optional[datetime] = None
