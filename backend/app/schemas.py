from pydantic import BaseModel


class RegisterIn(BaseModel):
    username: str
    password: str
    display_name: str = ""


class LoginIn(BaseModel):
    username: str
    password: str


class StudentIn(BaseModel):
    seat_no: str
    name: str
    gender: str = ""
    boarding_status: str = ""
    is_ji_du: bool = False
    phone1: str = ""
    phone2: str = ""
    phone3: str = ""
    address: str = ""
    status: str = "在读"
    height: str = ""
    vision: str = ""
    note: str = ""


class MeClassesIn(BaseModel):
    head_class_name: str = ""
    teach_class_names: list[str] = []
    academic_year: str = ""
    term: str = ""


class AdminUserUpdate(BaseModel):
    is_active: bool | None = None
    role: str | None = None
    head_class_id: int | None = None
    password: str | None = None
