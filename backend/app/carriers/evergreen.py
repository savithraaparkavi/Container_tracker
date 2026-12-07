import re
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from app.carriers.base import CarrierAdapter
from app.carriers.errors import (
    CarrierAccessRestrictedError,
    CarrierLayoutChangedError,
    CarrierNoShipmentError,
    CarrierUnavailableError,
    CarrierVerificationRequiredError,
)
from app.schemas.tracking import TrackingEvent, TrackingResult

TRACKING_URL = "https://ct.shipmentlink.com/servlet/TDB1_CargoTracking.do"
_TRACKING_HOST = "ct.shipmentlink.com"
_NO_SHIPMENT = re.compile(
    r"no information on container no|please enter a valid container no",
    re.IGNORECASE,
)
_CHALLENGE_TEXT = re.compile(
    r"captcha|verification code|complete the security check|access denied",
    re.IGNORECASE,
)
_FIELD_ALIASES = {
    "tracking_status": ("status", "currentstatus", "lateststatus"),
    "origin_port": ("origin", "originport", "portofloading", "placeofreceipt"),
    "destination_port": (
        "destination",
        "destinationport",
        "portofdischarge",
        "placeofdelivery",
    ),
    "current_location": ("currentlocation", "currentplace", "latestplace"),
    "vessel_name": ("vessel", "vesselname"),
    "voyage_number": ("voyage", "voyageno", "voyagenumber"),
    "container_type": ("containertype",),
    "estimated_arrival": ("eta", "estimatedarrival", "estimatedtimeofarrival"),
}
_EVENT_NAME_HEADERS = {"event", "eventdescription", "eventname", "eventstatus", "status"}
_LOCATION_HEADERS = {"location", "place", "eventlocation"}
_DATE_HEADERS = {"date", "eventdate", "eventtime", "datetime", "eventdatetime"}


def _normalize_label(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def _visible_text(soup: BeautifulSoup) -> str:
    for element in soup(["script", "style", "noscript"]):
        element.decompose()
    return " ".join(soup.stripped_strings)


def _has_verification_challenge(html: str) -> bool:
    soup = BeautifulSoup(html, "html.parser")
    return bool(_CHALLENGE_TEXT.search(_visible_text(soup)))


def _table_values(soup: BeautifulSoup) -> dict[str, str]:
    values: dict[str, str] = {}
    for row in soup.find_all("tr"):
        cells = row.find_all(["th", "td"], recursive=False)
        if len(cells) < 2:
            continue
        label = _normalize_label(cells[0].get_text(" ", strip=True))
        value = cells[-1].get_text(" ", strip=True)
        if label and value:
            values[label] = value
    return values


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None

    normalized = value.strip().replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(normalized)
    except ValueError:
        pass

    for date_format in (
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
        "%d/%m/%Y %H:%M",
        "%d/%m/%Y",
        "%d-%b-%Y %H:%M",
        "%d-%b-%Y",
    ):
        try:
            return datetime.strptime(value.strip(), date_format)
        except ValueError:
            continue
    return None


def _extract_events(soup: BeautifulSoup) -> list[TrackingEvent]:
    events: list[TrackingEvent] = []
    for table in soup.find_all("table"):
        rows = table.find_all("tr")
        for header_index, row in enumerate(rows):
            headers = [
                _normalize_label(cell.get_text(" ", strip=True))
                for cell in row.find_all(["th", "td"], recursive=False)
            ]
            event_index = next(
                (index for index, value in enumerate(headers) if value in _EVENT_NAME_HEADERS),
                None,
            )
            date_index = next(
                (index for index, value in enumerate(headers) if value in _DATE_HEADERS),
                None,
            )
            if event_index is None or date_index is None:
                continue
            location_index = next(
                (index for index, value in enumerate(headers) if value in _LOCATION_HEADERS),
                None,
            )

            for event_row in rows[header_index + 1 :]:
                cells = event_row.find_all(["th", "td"], recursive=False)
                if len(cells) != len(headers):
                    continue
                values = [cell.get_text(" ", strip=True) for cell in cells]
                event_name = values[event_index]
                if not event_name:
                    continue

                date_value = values[date_index]
                time_index = next(
                    (index for index, value in enumerate(headers) if value == "time"),
                    None,
                )
                if time_index is not None and time_index != date_index:
                    date_value = f"{date_value} {values[time_index]}".strip()
                location = (
                    values[location_index]
                    if location_index is not None and values[location_index]
                    else None
                )
                events.append(
                    TrackingEvent(
                        event_name=event_name,
                        location=location,
                        event_time=_parse_datetime(date_value),
                        source_description=event_name,
                    )
                )
    return events


def parse_tracking_response(
    container_id: str,
    html: str,
    retrieved_at: datetime | None = None,
) -> TrackingResult:
    soup = BeautifulSoup(html, "html.parser")
    page_text = _visible_text(soup)

    if _CHALLENGE_TEXT.search(page_text):
        raise CarrierVerificationRequiredError(
            "Evergreen requires a verification step. Open its official tracking page and try again later."
        )
    if _NO_SHIPMENT.search(page_text):
        raise CarrierNoShipmentError(
            "Evergreen returned no tracking information for this container."
        )
    if container_id.casefold() not in page_text.casefold():
        raise CarrierLayoutChangedError(
            "Evergreen's response did not confirm the requested container number."
        )

    table_values = _table_values(soup)
    fields: dict[str, str | datetime | None] = {
        "tracking_status": None,
        "origin_port": None,
        "destination_port": None,
        "current_location": None,
        "vessel_name": None,
        "voyage_number": None,
        "container_type": None,
        "estimated_arrival": None,
    }
    for field_name, aliases in _FIELD_ALIASES.items():
        value = next(
            (table_values[alias] for alias in aliases if table_values.get(alias)),
            None,
        )
        if field_name == "estimated_arrival":
            fields[field_name] = _parse_datetime(value)
        else:
            fields[field_name] = value

    events = _extract_events(soup)
    if not any(fields.values()) and not events:
        raise CarrierLayoutChangedError(
            "Evergreen's tracking page changed or returned an unrecognized result."
        )

    return TrackingResult(
        container_id=container_id,
        carrier_name="Evergreen",
        **fields,
        tracking_events=events,
        source_url=TRACKING_URL,
        retrieved_at=retrieved_at or datetime.now(timezone.utc),
        verification_status="verified",
    )


class EvergreenAdapter(CarrierAdapter):
    id = "evergreen"
    name = "Evergreen"
    adapter_name = "EvergreenAdapter"
    tracking_url = TRACKING_URL

    async def track(
        self,
        container_id: str,
        tracking_url: str | None = None,
    ) -> TrackingResult:
        target_url = tracking_url or self.tracking_url
        try:
            parsed_url = urlparse(target_url)
            port = parsed_url.port
        except ValueError as error:
            raise CarrierAccessRestrictedError(
                "Evergreen tracking must use its approved official tracking URL."
            ) from error
        if (
            parsed_url.scheme != "https"
            or parsed_url.hostname != _TRACKING_HOST
            or parsed_url.username is not None
            or parsed_url.password is not None
            or port not in (None, 443)
        ):
            raise CarrierAccessRestrictedError(
                "Evergreen tracking must use its approved official tracking URL."
            )

        timeout = httpx.Timeout(20.0, connect=8.0)
        async with httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=False,
            headers={"User-Agent": "HarborlineContainerTracker/0.1"},
        ) as client:
            try:
                page = await client.get(target_url)
                _check_response(page)
                if _has_verification_challenge(page.text):
                    raise CarrierVerificationRequiredError(
                        "Evergreen requires a verification step. Automated access has stopped."
                    )
                soup = BeautifulSoup(page.text, "html.parser")
                form = soup.find("form", attrs={"name": "frmCargo"})
                if form is None:
                    raise CarrierLayoutChangedError(
                        "Evergreen's public tracking form could not be found."
                    )

                payload: dict[str, str] = {}
                for field in form.find_all("input", attrs={"type": "hidden"}):
                    name = field.get("name")
                    if name:
                        payload[name] = field.get("value", "")
                payload.update(
                    {
                        "SEL": "s_cntr",
                        "NO": container_id,
                        "CNTR": container_id,
                        "TYPE": "CNTR",
                        "BL": "",
                        "bkno": "",
                    }
                )

                response = await client.post(
                    target_url,
                    data=payload,
                    headers={"Referer": target_url},
                )
                _check_response(response)
            except httpx.TimeoutException as error:
                raise CarrierUnavailableError(
                    "Evergreen's tracking page timed out. Please try again later."
                ) from error
            except httpx.RequestError as error:
                raise CarrierUnavailableError(
                    "Could not connect to Evergreen's public tracking page."
                ) from error
        return parse_tracking_response(container_id, response.text)


def _check_response(response: httpx.Response) -> None:
    try:
        parsed_url = urlparse(str(response.url))
        port = parsed_url.port
    except ValueError as error:
        raise CarrierAccessRestrictedError(
            "Evergreen redirected tracking to an unapproved website."
        ) from error
    if (
        parsed_url.scheme != "https"
        or parsed_url.hostname != _TRACKING_HOST
        or parsed_url.username is not None
        or parsed_url.password is not None
        or port not in (None, 443)
    ):
        raise CarrierAccessRestrictedError(
            "Evergreen redirected tracking to an unapproved website."
        )
    if response.status_code in {403, 429}:
        raise CarrierAccessRestrictedError(
            "Evergreen is temporarily restricting automated access. Use its official tracking page."
        )
    if response.status_code >= 500:
        raise CarrierUnavailableError(
            "Evergreen's tracking service is temporarily unavailable."
        )
    if response.status_code >= 400:
        raise CarrierUnavailableError(
            f"Evergreen's tracking page returned HTTP {response.status_code}."
        )
    if response.is_redirect:
        raise CarrierAccessRestrictedError(
            "Evergreen redirected tracking to an unapproved location."
        )
