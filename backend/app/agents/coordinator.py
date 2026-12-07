from app.carriers.errors import (
    CarrierConfigurationError,
    UnsupportedCarrierError,
)
from app.carriers.identifier import identify_carrier
from app.carriers.registry import get_carrier, get_carrier_record
from app.carriers.url_resolver import (
    TrackingUrlResolutionError,
    resolve_tracking_url,
)
from app.schemas.tracking import TrackingPreparation, TrackingResult


class TrackingCoordinator:
    async def track_by_company(
        self,
        container_id: str,
        company_name: str,
    ) -> TrackingPreparation | TrackingResult:
        identification = identify_carrier(company_name)
        if not identification["success"]:
            error = str(identification.get("error", "UNSUPPORTED_CARRIER"))
            message = str(
                identification.get(
                    "message",
                    "This shipping company is not currently supported.",
                )
            )
            if error == "TRACKING_URL_UNAVAILABLE":
                raise CarrierConfigurationError(message)
            raise UnsupportedCarrierError(message)

        carrier_id = str(identification["carrier_id"])
        carrier = get_carrier_record(carrier_id)
        if carrier is None:
            raise UnsupportedCarrierError(
                "This shipping company is not currently supported."
            )
        return await self._prepare_or_track(
            container_id,
            carrier.id,
            str(identification["matched_alias"]),
        )

    async def track(
        self,
        container_id: str,
        carrier_id: str,
    ) -> TrackingPreparation | TrackingResult:
        carrier = get_carrier_record(carrier_id)
        if carrier is None:
            raise UnsupportedCarrierError(
                "This shipping company is not currently supported."
            )
        return await self._prepare_or_track(
            container_id,
            carrier.id,
            carrier.official_name,
        )

    async def _prepare_or_track(
        self,
        container_id: str,
        carrier_id: str,
        matched_alias: str,
    ) -> TrackingPreparation | TrackingResult:
        carrier = get_carrier_record(carrier_id)
        adapter = get_carrier(carrier_id)
        if carrier is None or adapter is None:
            raise CarrierConfigurationError(
                "Carrier registry or adapter configuration is incomplete."
            )

        try:
            tracking_url = resolve_tracking_url(carrier)
        except TrackingUrlResolutionError as error:
            raise CarrierConfigurationError(str(error)) from error

        operation = adapter.prepare_tracking(
            container_id,
            tracking_url,
            carrier.tracking_method,
        )
        if carrier.support_status == "tracking_available":
            return await adapter.track(
                operation.container_id,
                operation.tracking_url,
            )

        return TrackingPreparation(
            container_id=operation.container_id,
            carrier_name=carrier.official_name,
            matched_alias=matched_alias,
            tracking_url=operation.tracking_url,
            tracking_method=operation.tracking_method,
            adapter=carrier.adapter_name,
            support_status=carrier.support_status,
            url_verification_status=carrier.url_verification_status,
            last_url_verification_date=carrier.last_url_verification_date,
            message=(
                "Carrier recognized and the tracking operation is prepared. "
                "No shipment lookup was performed and no shipment details were retrieved."
            ),
        )


tracking_coordinator = TrackingCoordinator()
