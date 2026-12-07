import pytest

from app.carriers.errors import (
    CarrierLayoutChangedError,
    CarrierNoShipmentError,
    CarrierVerificationRequiredError,
)
from app.carriers.evergreen import parse_tracking_response


def test_parse_tracking_result_from_carrier_page() -> None:
    html = """
    <html><body>
      <p>Container No. EISU1234560</p>
      <table>
        <tr><th>Current Status</th><td>Vessel Departed</td></tr>
        <tr><th>Port of Loading</th><td>Port Alpha</td></tr>
        <tr><th>Port of Discharge</th><td>Port Beta</td></tr>
        <tr><th>Vessel Name</th><td>Evergreen Example</td></tr>
        <tr><th>Voyage No.</th><td>012E</td></tr>
        <tr><th>Container Type</th><td>40ft Dry</td></tr>
        <tr><th>Estimated Arrival</th><td>2026-12-20</td></tr>
      </table>
      <table>
        <tr><th>Event</th><th>Location</th><th>Date</th><th>Time</th></tr>
        <tr><td>Vessel Departed</td><td>Port Alpha</td><td>2026-12-05</td><td>10:00</td></tr>
      </table>
    </body></html>
    """

    result = parse_tracking_response("EISU1234560", html)

    assert result.container_id == "EISU1234560"
    assert result.tracking_status == "Vessel Departed"
    assert result.origin_port == "Port Alpha"
    assert result.destination_port == "Port Beta"
    assert result.vessel_name == "Evergreen Example"
    assert result.voyage_number == "012E"
    assert result.container_type == "40ft Dry"
    assert result.estimated_arrival.isoformat() == "2026-12-20T00:00:00"
    assert len(result.tracking_events) == 1
    assert result.tracking_events[0].event_name == "Vessel Departed"
    assert result.tracking_events[0].event_time.isoformat() == "2026-12-05T10:00:00"


def test_no_shipment_response_is_reported_without_inventing_data() -> None:
    html = """
    <html><body>
      <p>No information on Container No, please enter a valid Container No</p>
    </body></html>
    """

    with pytest.raises(CarrierNoShipmentError):
        parse_tracking_response("EISU1234560", html)


def test_verification_challenge_is_not_bypassed() -> None:
    with pytest.raises(CarrierVerificationRequiredError):
        parse_tracking_response(
            "EISU1234560",
            "<html><body>CAPTCHA verification required</body></html>",
        )


def test_unrecognized_carrier_page_is_reported() -> None:
    with pytest.raises(CarrierLayoutChangedError):
        parse_tracking_response("EISU1234560", "<html><body>Unknown page</body></html>")
