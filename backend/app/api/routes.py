from fastapi import APIRouter, HTTPException

from app.agents.coordinator import tracking_coordinator
from app.carriers.errors import CarrierError
from app.carriers.identifier import identify_carrier
from app.carriers.registry import get_carriers
from app.schemas.tracking import (
    CarrierIdentification,
    CarrierInfo,
    TrackRequest,
    TrackingPreparation,
    TrackingResult,
)
from app.validators.iso6346 import ContainerIdError, validate_container_id

router = APIRouter()


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/carriers", response_model=list[CarrierInfo])
async def list_carriers() -> list[CarrierInfo]:
    return get_carriers()


@router.get(
    "/carriers/resolve/{company_name}",
    response_model=CarrierIdentification,
    response_model_exclude_none=True,
)
async def resolve_carrier(company_name: str) -> CarrierIdentification:
    return CarrierIdentification(**identify_carrier(company_name))


@router.post(
    "/track",
    response_model=TrackingPreparation | TrackingResult,
)
async def track_container(
    request: TrackRequest,
) -> TrackingPreparation | TrackingResult:
    try:
        container_id = validate_container_id(request.container_id)
    except ContainerIdError as error:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_container_id", "message": str(error)},
        ) from error

    try:
        if request.shipping_company is not None:
            return await tracking_coordinator.track_by_company(
                container_id,
                request.shipping_company,
            )
        if request.carrier_id is None:
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "unsupported_carrier",
                    "message": "Provide a shipping company name.",
                },
            )
        return await tracking_coordinator.track(container_id, request.carrier_id)
    except CarrierError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail={"code": error.code, "message": str(error)},
        ) from error
