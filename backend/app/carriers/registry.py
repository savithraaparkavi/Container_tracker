from dataclasses import dataclass
from datetime import date

from app.carriers.base import CarrierAdapter
from app.carriers.adapters.cma_cgm import CmaCgmAdapter
from app.carriers.adapters.hapag_lloyd import HapagLloydAdapter
from app.carriers.evergreen import EvergreenAdapter
from app.schemas.tracking import CarrierInfo


@dataclass(frozen=True)
class CarrierRecord:
    id: str
    official_name: str
    aliases: tuple[str, ...]
    official_website: str
    tracking_url: str
    tracking_method: str
    adapter_name: str
    support_status: str
    last_url_verification_date: date | None
    url_verification_status: str
    approved_tracking_domains: tuple[str, ...]


CARRIER_REGISTRY: dict[str, CarrierRecord] = {
    "cma_cgm": CarrierRecord(
        id="cma_cgm",
        official_name="CMA CGM",
        aliases=(
            "CMA-CGM",
            "CMA CGM Group",
            "CMA CGM S.A.",
            "Compagnie Maritime d'Affretement - Compagnie Generale Maritime",
        ),
        official_website="https://www.cma-cgm.com",
        tracking_url="https://www.cma-cgm.com/ebusiness/tracking",
        tracking_method="playwright",
        adapter_name="CmaCgmAdapter",
        support_status="resolution_only",
        last_url_verification_date=date(2026, 12, 7),
        url_verification_status="access_restricted",
        approved_tracking_domains=("www.cma-cgm.com",),
    ),
    "hapag_lloyd": CarrierRecord(
        id="hapag_lloyd",
        official_name="Hapag-Lloyd",
        aliases=("Hapag Lloyd", "Hapag-Lloyd AG", "Hapag Lloyd AG"),
        official_website="https://www.hapag-lloyd.com",
        tracking_url="https://www.hapag-lloyd.com/solutions/tracking/#/?language=en",
        tracking_method="playwright",
        adapter_name="HapagLloydAdapter",
        support_status="resolution_only",
        last_url_verification_date=date(2026, 12, 7),
        url_verification_status="access_restricted",
        approved_tracking_domains=("www.hapag-lloyd.com",),
    ),
    "evergreen": CarrierRecord(
        id="evergreen",
        official_name="Evergreen",
        aliases=("Evergreen Marine", "Evergreen Line"),
        official_website="https://www.shipmentlink.com",
        tracking_url=EvergreenAdapter.tracking_url,
        tracking_method="httpx",
        adapter_name="EvergreenAdapter",
        support_status="tracking_available",
        last_url_verification_date=date(2026, 12, 7),
        url_verification_status="verified",
        approved_tracking_domains=("ct.shipmentlink.com",),
    ),
}

_CARRIER_ADAPTERS: dict[str, CarrierAdapter] = {
    "cma_cgm": CmaCgmAdapter(),
    "hapag_lloyd": HapagLloydAdapter(),
    "evergreen": EvergreenAdapter(),
}


def get_carriers() -> list[CarrierInfo]:
    return [
        CarrierInfo(
            id=carrier.id,
            name=carrier.official_name,
            aliases=list(carrier.aliases),
            support_status=carrier.support_status,
        )
        for carrier in CARRIER_REGISTRY.values()
    ]


def get_carrier(carrier_id: str) -> CarrierAdapter | None:
    return _CARRIER_ADAPTERS.get(carrier_id)


def get_carrier_record(carrier_id: str) -> CarrierRecord | None:
    return CARRIER_REGISTRY.get(carrier_id)
