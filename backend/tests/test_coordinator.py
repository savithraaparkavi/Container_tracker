import asyncio
from datetime import datetime, timezone

import pytest

from app.agents import coordinator as coordinator_module
from app.agents.coordinator import TrackingCoordinator
from app.carriers.base import PreparedTrackingOperation
from app.carriers.errors import (
    CarrierConfigurationError,
    CarrierNoShipmentError,
)
from app.carriers.registry import CARRIER_REGISTRY, CarrierRecord
from app.schemas.tracking import TrackingPreparation, TrackingResult

CONTAINER_ID = "EISU1234560"
TEST_TRACKING_URL = "https://carrier.test/track"


class FakeAdapter:
    def __init__(self, result: TrackingResult | None = None, error: Exception | None = None) -> None:
        self.result = result
        self.error = error
        self.track_calls: list[tuple[str, str | None]] = []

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
        self.track_calls.append((container_id, tracking_url))

        if self.error is not None:
            raise self.error

        assert self.result is not None
        return self.result


def make_tracking_result() -> TrackingResult:
    return TrackingResult(
        container_id=CONTAINER_ID,
        carrier_name="Evergreen",
        source_url=TEST_TRACKING_URL,
        retrieved_at=datetime.now(timezone.utc),
        verification_status="verified",
    )


def install_test_dependencies(
    monkeypatch: pytest.MonkeyPatch,
    carrier: CarrierRecord,
    adapter: FakeAdapter | None,
) -> None:
    monkeypatch.setattr(
        coordinator_module,
        "get_carrier_record",
        lambda carrier_id: carrier if carrier_id == carrier.id else None,
    )
    monkeypatch.setattr(
        coordinator_module,
        "get_carrier",
        lambda carrier_id: adapter if carrier_id == carrier.id else None,
    )
    monkeypatch.setattr(
        coordinator_module,
        "resolve_tracking_url",
        lambda _carrier: TEST_TRACKING_URL,
    )


def test_tracking_available_carrier_calls_adapter_track(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    carrier = CARRIER_REGISTRY["evergreen"]
    adapter = FakeAdapter(result=make_tracking_result())
    install_test_dependencies(monkeypatch, carrier, adapter)

    result = asyncio.run(
        TrackingCoordinator().track(CONTAINER_ID, carrier.id)
    )

    assert result is adapter.result
    assert adapter.track_calls == [(CONTAINER_ID, TEST_TRACKING_URL)]


def test_resolution_only_carrier_returns_prepared_without_tracking(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    carrier = CARRIER_REGISTRY["cma_cgm"]
    adapter = FakeAdapter()
    install_test_dependencies(monkeypatch, carrier, adapter)

    result = asyncio.run(
        TrackingCoordinator().track(CONTAINER_ID, carrier.id)
    )

    assert isinstance(result, TrackingPreparation)
    assert result.request_status == "prepared"
    assert result.support_status == "resolution_only"
    assert "No shipment lookup was performed" in result.message
    assert adapter.track_calls == []


def test_adapter_no_shipment_error_is_propagated(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    carrier = CARRIER_REGISTRY["evergreen"]
    adapter_error = CarrierNoShipmentError(
        "No shipment information from the fake adapter."
    )
    adapter = FakeAdapter(error=adapter_error)
    install_test_dependencies(monkeypatch, carrier, adapter)

    with pytest.raises(
        CarrierNoShipmentError,
        match="No shipment information from the fake adapter",
    ) as raised:
        asyncio.run(
            TrackingCoordinator().track(CONTAINER_ID, carrier.id)
        )

    assert raised.value.code == "no_shipment_found"
    assert raised.value.status_code == 404
    assert adapter.track_calls == [(CONTAINER_ID, TEST_TRACKING_URL)]


def test_missing_adapter_raises_configuration_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    carrier = CARRIER_REGISTRY["evergreen"]
    install_test_dependencies(monkeypatch, carrier, adapter=None)

    with pytest.raises(CarrierConfigurationError) as raised:
        asyncio.run(
            TrackingCoordinator().track(CONTAINER_ID, carrier.id)
        )

    assert raised.value.code == "carrier_configuration_unavailable"
    assert raised.value.status_code == 503
