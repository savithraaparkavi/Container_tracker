import pytest
from fastapi.testclient import TestClient

from app.carriers.errors import CarrierNoShipmentError
from app.carriers.evergreen import EvergreenAdapter
from app.main import app

client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_carriers_endpoint_lists_configured_carriers() -> None:
    response = client.get("/api/carriers")

    assert response.status_code == 200
    carriers = response.json()
    assert [carrier["name"] for carrier in carriers] == [
        "CMA CGM",
        "Hapag-Lloyd",
        "Evergreen",
    ]


def test_track_rejects_an_incorrect_check_digit() -> None:
    response = client.post(
        "/api/track",
        json={"container_id": "ABCU1234562", "carrier_id": "not-configured"},
    )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_container_id"


def test_track_rejects_non_iso_container_example_before_resolution() -> None:
    response = client.post(
        "/api/track",
        json={"container_id": "ABCD1234567", "shipping_company": "Hapag Lloyd"},
    )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_container_id"


def test_track_does_not_claim_unsupported_carrier_is_available() -> None:
    response = client.post(
        "/api/track",
        json={"container_id": "ABCU1234560", "carrier_id": "not-configured"},
    )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unsupported_carrier"


def test_resolve_endpoint_returns_hapag_lloyd_official_page() -> None:
    response = client.get("/api/carriers/resolve/Hapag%20Lloyd")

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["carrier_name"] == "Hapag-Lloyd"
    assert response.json()["matched_alias"] == "Hapag Lloyd"
    assert response.json()["tracking_url"].startswith(
        "https://www.hapag-lloyd.com/"
    )
    assert response.json()["url_verification_status"] == "access_restricted"


def test_resolve_endpoint_returns_explicit_unsupported_result() -> None:
    response = client.get("/api/carriers/resolve/Unrelated%20Shipping")

    assert response.status_code == 200
    assert response.json() == {
        "success": False,
        "error": "UNSUPPORTED_CARRIER",
        "message": "This shipping company is not currently supported.",
    }


def test_track_prepares_cma_cgm_request_without_claiming_shipment_data() -> None:
    response = client.post(
        "/api/track",
        json={"container_id": "ABCU1234560", "shipping_company": "cma-cgm"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["request_status"] == "prepared"
    assert body["carrier_name"] == "CMA CGM"
    assert body["tracking_url"] == "https://www.cma-cgm.com/ebusiness/tracking"
    assert body["support_status"] == "resolution_only"
    assert "No shipment lookup was performed" in body["message"]


def test_track_rejects_user_supplied_tracking_url() -> None:
    response = client.post(
        "/api/track",
        json={
            "container_id": "ABCU1234560",
            "shipping_company": "Hapag Lloyd",
            "tracking_url": "https://attacker.example",
        },
    )

    assert response.status_code == 422


def test_track_exposes_carrier_no_result_as_not_found(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def no_shipment(
        self: EvergreenAdapter,
        container_id: str,
        tracking_url: str | None = None,
    ) -> None:
        raise CarrierNoShipmentError("Evergreen returned no tracking information.")

    monkeypatch.setattr(EvergreenAdapter, "track", no_shipment)
    response = client.post(
        "/api/track",
        json={"container_id": "EISU1234560", "carrier_id": "evergreen"},
    )

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "no_shipment_found"
