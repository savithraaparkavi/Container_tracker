from app.carriers.normalizer import normalize_company_name
from app.carriers.registry import CARRIER_REGISTRY
from app.carriers.url_resolver import TrackingUrlResolutionError, resolve_tracking_url


def identify_carrier(company_name: str) -> dict[str, object]:
    normalized_name = normalize_company_name(company_name)
    if not normalized_name:
        return _unsupported_carrier()

    for carrier in CARRIER_REGISTRY.values():
        aliases = (carrier.official_name, *carrier.aliases)
        if not any(
            normalized_name == normalize_company_name(alias) for alias in aliases
        ):
            continue

        try:
            tracking_url = resolve_tracking_url(carrier)
        except TrackingUrlResolutionError as error:
            return {
                "success": False,
                "error": "TRACKING_URL_UNAVAILABLE",
                "message": str(error),
            }

        return {
            "success": True,
            "carrier_id": carrier.id,
            "carrier_name": carrier.official_name,
            "matched_alias": " ".join(company_name.split()),
            "tracking_url": tracking_url,
            "tracking_method": carrier.tracking_method,
            "adapter": carrier.adapter_name,
            "support_status": carrier.support_status,
            "url_verification_status": carrier.url_verification_status,
            "last_url_verification_date": carrier.last_url_verification_date,
        }

    return _unsupported_carrier()


def _unsupported_carrier() -> dict[str, object]:
    return {
        "success": False,
        "error": "UNSUPPORTED_CARRIER",
        "message": "This shipping company is not currently supported.",
    }
