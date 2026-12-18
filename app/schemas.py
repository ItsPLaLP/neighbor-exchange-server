from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


ItemStatus = Literal["available", "reserved", "exchanged"]
RequestStatus = Literal["pending", "accepted", "rejected"]


class ItemCreate(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=2000)
    category: str = Field(min_length=2, max_length=50)
    condition: str = Field(min_length=2, max_length=30)
    owner_name: str = Field(min_length=2, max_length=80)

    @field_validator("title", "category", "condition", "owner_name")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Поле не должно быть пустым")
        return value


class ItemUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    category: str | None = Field(default=None, min_length=2, max_length=50)
    condition: str | None = Field(default=None, min_length=2, max_length=30)

    @model_validator(mode="before")
    @classmethod
    def reject_null_values(cls, data):
        if isinstance(data, dict) and any(value is None for value in data.values()):
            raise ValueError("Для изменения поля передайте непустое значение")
        return data

    @field_validator("title", "category", "condition")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("Поле не должно быть пустым")
        return value


class ItemStatusUpdate(BaseModel):
    status: Literal["exchanged"]


class ItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    category: str
    condition: str
    owner_name: str
    status: ItemStatus
    created_at: datetime


class ExchangeRequestCreate(BaseModel):
    requester_name: str = Field(min_length=2, max_length=80)
    message: str = Field(default="", max_length=1000)

    @field_validator("requester_name")
    @classmethod
    def strip_requester_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Имя не должно быть пустым")
        return value


class ExchangeRequestStatusUpdate(BaseModel):
    status: Literal["accepted", "rejected"]


class ExchangeRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_id: int
    requester_name: str
    message: str
    status: RequestStatus
    created_at: datetime
