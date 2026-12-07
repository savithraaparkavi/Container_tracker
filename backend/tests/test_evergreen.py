import asyncio
from urllib.parse import parse_qs

import httpx
import pytest

from app.carriers import evergreen as evergreen_module
from app.carriers.errors import (
    CarrierAccessRestrictedError,
    CarrierLayoutChangedError,
    CarrierNoShipmentError,
    CarrierUnavailableError,
    CarrierVerificationRequiredError,
)
from app.carriers.evergreen import EvergreenAdapter, TRACKING_URL, parse_tracking_response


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


_FORM_HTML = """
<html><body>
  <form name="frmCargo">
    <input type="hidden" name="fixtureToken" value="token-123">
    <input type="hidden" name="language" value="en">
  </form>
</body></html>
"""

_RESULT_HTML = """
<html><body>
  <p>Container No. EISU1234560</p>
  <table><tr><th>Current Status</th><td>Vessel Departed</td></tr></table>
</body></html>
"""


def _install_mock_transport(
    monkeypatch: pytest.MonkeyPatch,
    handler: object,
) -> None:
    original_async_client = httpx.AsyncClient
    monkeypatch.setattr(
        evergreen_module.httpx,
        "AsyncClient",
        lambda *args, **kwargs: original_async_client(
            *args,
            transport=httpx.MockTransport(handler),
            **kwargs,
        ),
    )


def test_track_gets_form_then_posts_hidden_fields_and_container_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        html = _FORM_HTML if request.method == "GET" else _RESULT_HTML
        return httpx.Response(200, text=html, request=request)

    _install_mock_transport(monkeypatch, handler)

    result = asyncio.run(EvergreenAdapter().track("EISU1234560"))

    assert [request.method for request in requests] == ["GET", "POST"]
    assert all(str(request.url) == TRACKING_URL for request in requests)
    assert requests[1].headers["referer"] == TRACKING_URL
    payload = parse_qs(requests[1].content.decode())
    assert payload["fixtureToken"] == ["token-123"]
    assert payload["language"] == ["en"]
    assert payload["NO"] == ["EISU1234560"]
    assert payload["CNTR"] == ["EISU1234560"]
    assert result.container_id == "EISU1234560"
    assert result.tracking_status == "Vessel Departed"
    assert result.verification_status == "verified"


@pytest.mark.parametrize(
    ("failing_method", "failure_type"),
    [
        ("GET", httpx.ReadTimeout),
        ("POST", httpx.ReadTimeout),
        ("GET", httpx.ConnectError),
        ("POST", httpx.ConnectError),
    ],
)
def test_track_maps_timeouts_and_connection_errors_to_unavailable(
    monkeypatch: pytest.MonkeyPatch,
    failing_method: str,
    failure_type: type[Exception],
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == failing_method:
            if failure_type is httpx.ReadTimeout:
                raise httpx.ReadTimeout("mock timeout", request=request)
            raise httpx.ConnectError("mock connection failure", request=request)
        return httpx.Response(200, text=_FORM_HTML, request=request)

    _install_mock_transport(monkeypatch, handler)

    with pytest.raises(CarrierUnavailableError):
        asyncio.run(EvergreenAdapter().track("EISU1234560"))


@pytest.mark.parametrize(
    ("status_code", "error_type"),
    [
        (403, CarrierAccessRestrictedError),
        (404, CarrierUnavailableError),
        (429, CarrierAccessRestrictedError),
        (500, CarrierUnavailableError),
    ],
)
def test_track_maps_http_statuses(
    monkeypatch: pytest.MonkeyPatch,
    status_code: int,
    error_type: type[Exception],
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, request=request)

    _install_mock_transport(monkeypatch, handler)

    with pytest.raises(error_type):
        asyncio.run(EvergreenAdapter().track("EISU1234560"))


@pytest.mark.parametrize(
    "target_url",
    [
        "http://ct.shipmentlink.com/servlet/TDB1_CargoTracking.do",
        "https://other.example/servlet/TDB1_CargoTracking.do",
        "https://ct.shipmentlink.com:8443/servlet/TDB1_CargoTracking.do",
    ],
)
def test_track_rejects_unapproved_tracking_urls(
    monkeypatch: pytest.MonkeyPatch,
    target_url: str,
) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, text=_FORM_HTML, request=request)

    _install_mock_transport(monkeypatch, handler)

    with pytest.raises(CarrierAccessRestrictedError):
        asyncio.run(EvergreenAdapter().track("EISU1234560", target_url))

    assert requests == []


def test_track_rejects_redirects_without_following_them(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            302,
            headers={"Location": "https://other.example/track"},
            request=request,
        )

    _install_mock_transport(monkeypatch, handler)

    with pytest.raises(CarrierAccessRestrictedError):
        asyncio.run(EvergreenAdapter().track("EISU1234560"))

    assert [request.method for request in requests] == ["GET"]


@pytest.mark.parametrize(
    "response_url",
    [
        "https://other.example/track",
        "http://ct.shipmentlink.com/track",
        "https://ct.shipmentlink.com:8443/track",
    ],
)
def test_check_response_rejects_unapproved_response_urls(response_url: str) -> None:
    response = httpx.Response(200, request=httpx.Request("GET", response_url))
    with pytest.raises(CarrierAccessRestrictedError):
        evergreen_module._check_response(response)



def test_track_reports_missing_form_without_posting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, text="<html><body>Unexpected page</body></html>", request=request)

    _install_mock_transport(monkeypatch, handler)

    with pytest.raises(CarrierLayoutChangedError):
        asyncio.run(EvergreenAdapter().track("EISU1234560"))

    assert [request.method for request in requests] == ["GET"]


def test_track_rejects_unexpected_post_html_without_weakening_identity_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(200, text=_FORM_HTML, request=request)
        return httpx.Response(
            200,
            text=_RESULT_HTML.replace("EISU1234560", "ABCU1234560"),
            request=request,
        )

    _install_mock_transport(monkeypatch, handler)

    with pytest.raises(CarrierLayoutChangedError):
        asyncio.run(EvergreenAdapter().track("EISU1234560"))
