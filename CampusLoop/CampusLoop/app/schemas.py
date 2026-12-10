"""Request validation models and shared constants (Pydantic)."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator

CATEGORIES = [
    "Electronics",
    "Books and Notes",
    "Documents",
    "Accessories",
    "Clothing",
    "Other",
]

LOCATIONS = [
    "Central Library",
    "Computer Laboratories",
    "Business Department",
    "Cafeteria",
    "Main Auditorium",
    "Sports Complex",
    "Parking Area",
    "Other Campus Areas",
]

REPORT_TYPES = ["Lost", "Found"]
ITEM_STATUSES = ["Open", "Claimed", "Returned"]
CLAIM_STATUSES = ["Pending", "Approved", "Rejected"]

# Simple email format check: something@something.something
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class ItemCreate(BaseModel):
    """Body of POST /api/items."""

    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=2, max_length=100)
    description: str = Field(min_length=10, max_length=1000)
    category: str
    location: str
    report_type: str
    report_date: date
    contact_name: str = Field(min_length=2, max_length=80)
    contact_email: str = Field(pattern=EMAIL_PATTERN, max_length=120)

    @field_validator("category")
    @classmethod
    def check_category(cls, value):
        if value not in CATEGORIES:
            raise ValueError("Choose one of: " + ", ".join(CATEGORIES))
        return value

    @field_validator("location")
    @classmethod
    def check_location(cls, value):
        if value not in LOCATIONS:
            raise ValueError("Choose a listed campus location")
        return value

    @field_validator("report_type")
    @classmethod
    def check_report_type(cls, value):
        if value not in REPORT_TYPES:
            raise ValueError("report_type must be 'Lost' or 'Found'")
        return value

    @field_validator("report_date")
    @classmethod
    def check_not_future(cls, value):
        if value > date.today():
            raise ValueError("The date cannot be in the future")
        return value


class ClaimCreate(BaseModel):
    """Body of POST /api/items/{item_id}/claims."""

    model_config = ConfigDict(str_strip_whitespace=True)

    claimant_name: str = Field(min_length=2, max_length=80)
    claimant_email: str = Field(pattern=EMAIL_PATTERN, max_length=120)
    explanation: str = Field(min_length=20, max_length=1000)
    identifying_details: str = Field(min_length=5, max_length=500)
