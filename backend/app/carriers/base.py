from dataclasses import dataclass

from app.carriers.errors import CarrierAdapterNotImplementedError
from app.schemas.tracking import TrackingResult


@dataclass(frozen=True)
class PreparedTrackingOperation:
    container_id: str
    tracking_url: str
    tracking_method: str


class CarrierAdapter:
    """Shared contract for preparing and executing carrier-specific lookups."""

    id: str
    name: str
    adapter_name: str

    def prepare_tracking(
        self,
        container_id: str,
        tracking_url: str,
        tracking_method: str,
    ) -> PreparedTrackingOperation:
        return PreparedTrackingOperation(
            container_id=container_id,
            tracking_url=tracking_url,
            tracking_method=tracking_method,
        )

    async def track(
        self,
        container_id: str,
        tracking_url: str | None = None,
    ) -> TrackingResult:
        raise CarrierAdapterNotImplementedError(
            f"{self.name} tracking automation is not implemented."
        )
