from urllib.parse import urlsplit

from app.carriers.registry import CarrierRecord


class TrackingUrlResolutionError(ValueError):
    pass


def resolve_tracking_url(carrier: CarrierRecord | None) -> str:
    if carrier is None:
        raise TrackingUrlResolutionError("Carrier registry entry is missing.")
    if not carrier.tracking_url:
        raise TrackingUrlResolutionError("Carrier tracking URL is not configured.")

    try:
        parsed = urlsplit(carrier.tracking_url)
        port = parsed.port
    except ValueError as error:
        raise TrackingUrlResolutionError("Carrier tracking URL is invalid.") from error

    if (
        parsed.scheme.casefold() != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or port not in (None, 443)
        or not parsed.path
    ):
        raise TrackingUrlResolutionError("Carrier tracking URL must be a valid HTTPS URL.")

    hostname = parsed.hostname.casefold()
    approved_domains = {domain.casefold() for domain in carrier.approved_tracking_domains}
    if hostname not in approved_domains:
        raise TrackingUrlResolutionError(
            "Carrier tracking URL host is not on the approved carrier-domain list."
        )

    return carrier.tracking_url
