from datetime import datetime
from typing import Optional, List, Literal
from pydantic import BaseModel, EmailStr, Field, field_validator

# --- Auth ---
class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    role: Literal["friend", "official", "me"] = "friend"
    dob: str = ""
    phone: str = ""
    passcode: str = ""

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Enter your full name (at least 2 characters).")
        return value

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 bytes when encoded.")
        if not any(char.isalpha() for char in value) or not any(char.isdigit() for char in value):
            raise ValueError("Use at least one letter and one number in your password.")
        return value

    @field_validator("dob")
    @classmethod
    def validate_dob(cls, value: str) -> str:
        if not value:
            return value
        from datetime import date
        try:
            parsed = date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("Enter a valid date of birth.") from exc
        if parsed > date.today():
            raise ValueError("Date of birth cannot be in the future.")
        return value

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        value = value.strip()
        digits = "".join(char for char in value if char.isdigit())
        if value and (len(digits) < 7 or len(digits) > 15 or any(char not in "+0123456789 ()-" for char in value)):
            raise ValueError("Enter a valid phone number, including country code if applicable.")
        return value

class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class GoogleCredentialIn(BaseModel):
    credential: str = Field(min_length=20, max_length=5000)

class UserOut(BaseModel):
    id: int
    name: str
    email: EmailStr
    role: str
    dob: str
    phone: str
    class Config: from_attributes = True

class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut

# --- Moments ---
class MomentIn(BaseModel):
    title: str = ""
    caption: str = ""
    date: str = ""
    src: str

class MomentOut(MomentIn):
    id: int
    created_at: datetime
    class Config: from_attributes = True

# --- Videos ---
class VideoIn(BaseModel):
    title: str = ""
    desc: str = ""
    url: str

class VideoOut(VideoIn):
    id: int
    created_at: datetime
    class Config: from_attributes = True

# --- Music ---
class MusicIn(BaseModel):
    title: str
    artist: str = "Whitney Mwikali"
    cover_url: str = ""
    file_url: str

class MusicOut(MusicIn):
    id: int
    created_at: datetime
    class Config: from_attributes = True

# --- Resume ---
class ResumeIn(BaseModel):
    summary: str = ""
    skills: List[str] = []
    experience: List[dict] = []
    education: List[dict] = []

class ResumeOut(ResumeIn):
    updated_at: datetime
    class Config: from_attributes = True

# --- Tasks ---
class TaskIn(BaseModel):
    text: str
    due: str = ""

class TaskUpdate(BaseModel):
    text: Optional[str] = None
    due: Optional[str] = None
    done: Optional[bool] = None
    notified: Optional[bool] = None

class TaskOut(BaseModel):
    id: int
    text: str
    due: str
    done: bool
    notified: bool
    class Config: from_attributes = True

# --- Contacts ---
class ContactIn(BaseModel):
    name: str
    phone: str = ""
    email: str = ""
    dob: str = ""

class ContactOut(ContactIn):
    id: int
    class Config: from_attributes = True


# --- Contact messages ---
class ContactMessageIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    subject: str = Field(default="", max_length=200)
    message: str = Field(min_length=5, max_length=5000)
    website: str = Field(default="", max_length=200)

    @field_validator("name", "subject", "message")
    @classmethod
    def trim_message_fields(cls, value: str, info):
        normalized = " ".join(value.split()) if info.field_name != "message" else value.strip()
        if info.field_name in {"name", "message"} and not normalized:
            raise ValueError("This field cannot be blank.")
        return normalized


class ContactMessageOut(BaseModel):
    id: int
    name: str
    email: EmailStr
    subject: str
    message: str
    is_read: bool
    created_at: datetime
    class Config: from_attributes = True


# --- Newsletter ---
class SubscriberIn(BaseModel):
    email: EmailStr


class SubscriberOut(SubscriberIn):
    id: int
    subscribed_at: datetime
    class Config: from_attributes = True


# --- Reactions and comments ---
class ReactionIn(BaseModel):
    moment_id: int = Field(gt=0)
    emoji: str = Field(min_length=1, max_length=10)


class ReactionSummary(BaseModel):
    emoji: str
    count: int
    reacted: bool


class CommentIn(BaseModel):
    moment_id: int = Field(gt=0)
    body: str = Field(min_length=1, max_length=2000)

    @field_validator("body")
    @classmethod
    def nonblank_comment(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Comment cannot be blank.")
        return value


class CommentOut(BaseModel):
    id: int
    moment_id: int
    user_id: int
    name: str
    body: str
    created_at: datetime


# --- Guestbook ---
class GuestbookIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)

    @field_validator("message")
    @classmethod
    def nonblank_guestbook_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message cannot be blank.")
        return value


class GuestbookOut(BaseModel):
    id: int
    user_id: int
    name: str
    message: str
    hidden: bool = False
    created_at: datetime


# --- Blog ---
class BlogIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    excerpt: str = Field(default="", max_length=5000)
    body: str = Field(min_length=1, max_length=50000)
    cover_url: str = Field(default="", max_length=2000)
    published: bool = False

    @field_validator("title", "body")
    @classmethod
    def nonblank_blog_fields(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Title and post body cannot be blank.")
        return value


class BlogUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    excerpt: Optional[str] = Field(default=None, max_length=5000)
    body: Optional[str] = Field(default=None, min_length=1, max_length=50000)
    cover_url: Optional[str] = Field(default=None, max_length=2000)
    published: Optional[bool] = None


class BlogOut(BlogIn):
    id: int
    slug: str
    created_at: datetime
    updated_at: datetime
    class Config: from_attributes = True


class BlogSummary(BaseModel):
    id: int
    slug: str
    title: str
    excerpt: str
    cover_url: str
    created_at: datetime
    class Config: from_attributes = True


# --- Analytics ---
class VisitIn(BaseModel):
    path: str = Field(min_length=1, max_length=200)
    referrer: str = Field(default="", max_length=2000)