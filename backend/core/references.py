"""Which approved reference records apply to a given business."""
import re

from .models import ReferenceRecord

LOCAL_SUFFIX = re.compile(r"\s+(sub-?metropolitan city|metropolitan city|municipality|rural municipality)$")


def _place(value):
    return LOCAL_SUFFIX.sub("", (value or "").strip().lower())


def _location_applies(record, business):
    location = record.location.strip()
    if not location:
        return True
    if record.kind == "Items":
        # Market price estimates use broad tiers; the label is shown to the user.
        return True
    if LOCAL_SUFFIX.search(location.lower()):
        # A local-government rule applies only inside that local government.
        return _place(location) in {_place(business.municipality), _place(business.location)} - {""}
    places = {business.district, business.province, business.municipality, business.location}
    return location.lower() in {p.strip().lower() for p in places if p}


def _type_applies(record, business):
    wanted = [w.strip().lower() for w in record.business_type.split(";") if w.strip()]
    if not wanted:
        return True
    have = [h.lower() for h in (business.business_type, business.industry, business.category) if h]
    return any(w in h or h in w for w in wanted for h in have)


def _structure_applies(record, business):
    wanted = record.legal_structure.strip().lower()
    have = business.legal_structure.strip().lower()
    if not wanted or not have or have == "not decided":
        return True
    return wanted == have or (wanted == "company" and "company" in have)


def is_official(record):
    quality = record.data_quality.lower()
    return quality.startswith("official") and "secondary" not in quality


def applicable(business, kind=None):
    queryset = ReferenceRecord.objects.filter(status="Approved")
    if kind:
        queryset = queryset.filter(kind=kind)
    return [
        record
        for record in queryset.order_by("kind", "id")
        if _location_applies(record, business)
        and _type_applies(record, business)
        and _structure_applies(record, business)
    ]


def summarise(record):
    """Compact, JSON-safe form used by the advisor and reports."""

    def number(value):
        return None if value is None else float(value)

    return {
        "id": record.id,
        "kind": record.kind,
        "name": record.name,
        "description": record.description[:400],
        "authority": record.authority,
        "location": record.location or "Nepal",
        "applies_to": record.legal_structure or record.business_type or "General",
        "minimum": number(record.minimum),
        "maximum": number(record.maximum),
        "unit": record.unit,
        "source": record.source,
        "source_url": record.source_url,
        "confidence": record.data_quality or "Not stated",
        "official": is_official(record),
        "last_verified": str(record.last_verified) if record.last_verified else None,
    }
