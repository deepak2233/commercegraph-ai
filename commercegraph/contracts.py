from __future__ import annotations
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, field_validator

class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

class SearchRequest(StrictModel):
    query: str = Field(min_length=1, max_length=400)
    max_price: float | None = Field(default=None, ge=0, le=1000000, allow_inf_nan=False)
    currency: Literal["GBP", "USD", "EUR", "INR"] = "GBP"
    require_in_stock: bool = False
    delivery_by: datetime | None = None
    allow_historical_price: bool = False
    limit: int = Field(default=10, ge=1, le=30)
    ranking: Literal["relevance", "outcome"] = "outcome"
    @field_validator("delivery_by")
    @classmethod
    def timezone_required(cls, v):
        if v is not None and v.tzinfo is None:
            raise ValueError("delivery_by must include timezone")
        return v

class ActionRequest(StrictModel):
    decision_id: str = Field(min_length=1,max_length=64)
    product_id: str = Field(min_length=1,max_length=128)
    action: Literal["explain", "reserve", "promise_delivery", "discount", "refund"]
    idempotency_key: str = Field(min_length=8,max_length=128)

class EventRequest(StrictModel):
    event_id: str = Field(min_length=8,max_length=128)
    decision_id: str = Field(min_length=1,max_length=64)
    product_id: str = Field(min_length=1,max_length=128)
    outcome: Literal["clicked", "purchased", "cancelled", "returned"]
    occurred_at: datetime
    @field_validator("occurred_at")
    @classmethod
    def tz_required(cls,v):
        if v.tzinfo is None: raise ValueError("occurred_at must include timezone")
        return v
