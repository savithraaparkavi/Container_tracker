from dataclasses import replace

import pytest

from app.carriers.identifier import identify_carrier
from app.carriers.normalizer import normalize_company_name
from app.carriers.registry import CARRIER_REGISTRY
from app.carriers.url_resolver import (
    TrackingUrlResolutionError,
    resolve_tracking_url,
)


@pytest.mark.parametrize(
    ("name", "carrier_id"),
    [
        ("CMA CGM", "cma_cgm"),
        ("cma-cgm", "cma_cgm"),
        ("  CMA   CGM  ", "cma_cgm"),
        ("Hapag Lloyd", "hapag_lloyd"),
        ("hapag lloyd", "hapag_lloyd"),
        ("HAPAG-LLOYD", "hapag_lloyd"),
        ("Hapag‑Lloyd", "hapag_lloyd"),
        ("Evergreen Marine", "evergreen"),
    ],
)
def test_identify_carrier_aliases(name: str, carrier_id: str) -> None:
    result = identify_carrier(name)

    assert result["success"] is True
    assert result["carrier_id"] == carrier_id
    assert result["tracking_url"].startswith("https://")


def test_name_normalization_does_not_match_partial_or_unrelated_names() -> None:
    assert normalize_company_name(" C M A ") != normalize_company_name("CMA CGM")
    assert identify_carrier("Hapag")["error"] == "UNSUPPORTED_CARRIER"
    assert identify_carrier("Unrelated Shipping")["error"] == "UNSUPPORTED_CARRIER"


def test_identifier_returns_the_input_alias_and_official_name() -> None:
    result = identify_carrier("Hapag Lloyd")

    assert result["matched_alias"] == "Hapag Lloyd"
    assert result["carrier_name"] == "Hapag-Lloyd"
    assert result["tracking_url"] == CARRIER_REGISTRY["hapag_lloyd"].tracking_url


def test_missing_registry_entry_is_unsupported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delitem(CARRIER_REGISTRY, "hapag_lloyd")

    result = identify_carrier("Hapag Lloyd")

    assert result == {
        "success": False,
        "error": "UNSUPPORTED_CARRIER",
        "message": "This shipping company is not currently supported.",
    }


def test_url_resolver_rejects_missing_carrier() -> None:
    with pytest.raises(TrackingUrlResolutionError, match="registry entry is missing"):
        resolve_tracking_url(None)


def test_url_resolver_rejects_missing_url() -> None:
    carrier = replace(CARRIER_REGISTRY["cma_cgm"], tracking_url="")

    with pytest.raises(TrackingUrlResolutionError, match="not configured"):
        resolve_tracking_url(carrier)


@pytest.mark.parametrize(
    "tracking_url",
    [
        "http://www.cma-cgm.com/ebusiness/tracking",
        "https://attacker.example/tracking",
        "https://www.cma-cgm.com.attacker.example/tracking",
        "https://user@www.cma-cgm.com/ebusiness/tracking",
    ],
)
def test_url_resolver_rejects_invalid_or_untrusted_urls(
    tracking_url: str,
) -> None:
    carrier = replace(CARRIER_REGISTRY["cma_cgm"], tracking_url=tracking_url)

    with pytest.raises(TrackingUrlResolutionError):
        resolve_tracking_url(carrier)
