from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TrackRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    container_id: str = Field(min_length=1, max_length=32)
    shipping_company: str | None = Field(default=None, min_length=1, max_length=120)
    carrier_id: str | None = Field(default=None, min_length=1, max_length=64)

    @model_validator(mode="after")
    def require_shipping_company_or_legacy_id(self) -> "TrackRequest":
        if self.shipping_company is None and self.carrier_id is None:
            raise ValueError("Provide a shipping_company name.")
        return self


class CarrierInfo(BaseModel):
    id: str
    name: str
    aliases: list[str]
    support_status: str


class CarrierIdentification(BaseModel):
    success: bool
    carrier_id: str | None = None
    carrier_name: str | None = None
    matched_alias: str | None = None
    tracking_url: str | None = None
    tracking_method: str | None = None
    adapter: str | None = None
    support_status: str | None = None
    url_verification_status: str | None = None
    last_url_verification_date: date | None = None
    error: str | None = None
    message: str | None = None


class TrackingPreparation(BaseModel):
    success: Literal[True] = True
    request_status: Literal["prepared"] = "prepared"
    container_id: str
    carrier_name: str
    matched_alias: str
    tracking_url: str
    tracking_method: str
    adapter: str
    support_status: str
    url_verification_status: str
    last_url_verification_date: date | None
    message: str


class TrackingEvent(BaseModel):
    event_name: str
    location: str | None = None
    event_time: datetime | None = None
    source_description: str | None = None


class TrackingResult(BaseModel):
    container_id: str
    carrier_name: str
    tracking_status: str | None = None
    origin_port: str | None = None
    destination_port: str | None = None
    current_location: str | None = None
    vessel_name: str | None = None
    voyage_number: str | None = None
    container_type: str | None = None
    estimated_arrival: datetime | None = None
    tracking_events: list[TrackingEvent] = Field(default_factory=list)
    source_url: str
    source_updated_at: datetime | None = None
    retrieved_at: datetime
    verification_status: str
