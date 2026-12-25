"""Excel reference import. Nothing imported here is ever approved automatically."""
import io
import re
import zipfile
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from django.db import transaction
from openpyxl import load_workbook

from .models import AuditLog, ImportBatch, ReferenceRecord

SHEETS = ("Items", "Registration_fees", "Employment_rules", "Premises_rules")
MAX_BYTES = 10 * 1024 * 1024
MAX_UNZIPPED = 80 * 1024 * 1024
MAX_ROWS = 5000
ALIASES = {
    "name": ["name", "item", "item_name", "requirement", "requirement_name", "rule", "position"],
    "minimum": ["minimum", "low_npr", "low", "min_cost", "minimum_cost", "min", "cost_min", "fee_npr", "fee_min_npr", "fee", "amount"],
    "maximum": ["maximum", "high_npr", "high", "max_cost", "maximum_cost", "max", "cost_max", "fee_npr", "fee_max_npr"],
    "typical": ["typical", "typical_npr"],
    "source_url": ["source_url", "url", "reference_url", "link"],
    "business_type": ["business_type", "business_category"],
    "effective_date": ["effective_date", "effective_from", "date"],
}
GENERAL_PLACES = ("all", "nepal")


def text(value):
    if value is None:
        return ""
    if isinstance(value, (datetime, date)):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, float):
        value = format(round(value, 10), "f").rstrip("0").rstrip(".")
    return str(value).strip()


def slug(value):
    return re.sub(r"[^a-z0-9]+", "_", text(value).lower()).strip("_")


def first(row, key):
    for candidate in ALIASES.get(key, [key]):
        if row.get(candidate):
            return row[candidate]
    return ""


def parse_number(value):
    value = text(value).replace(",", "")
    if not value:
        return None
    try:
        number = Decimal(value)
    except InvalidOperation:
        return None
    return number if number.is_finite() and 0 <= number < Decimal(10) ** 13 else None


def parse_date(value):
    try:
        return datetime.strptime(text(value)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def general(value, words=("all",)):
    return "" if value.lower() in words or value.lower().startswith("all ") else value


def header_rows(rows):
    """A normal sheet: one header row followed by data."""
    headers = [slug(c) for c in rows[0]]
    for number, values in enumerate(rows[1:], 2):
        row = {h: text(v) for h, v in zip(headers, values) if h}
        if any(row.values()):
            yield number, row


def record(sheet, number, raw, warnings, **fields):
    name = fields.get("name", "")
    if not name:
        warnings.append(f"{sheet} row {number}: missing name, skipped")
        return None
    url = fields.get("source_url", "")
    if url and not re.match(r"https?://", url):
        url = "https://" + url if re.match(r"[\w-]+(\.[\w-]+)+/", url) else ""
        fields["source_url"] = url
    low, high = fields.get("minimum"), fields.get("maximum")
    if low is not None and high is not None and low > high:
        warnings.append(f"{sheet} row {number}: minimum exceeds maximum")
    if not url:
        warnings.append(f"{sheet} row {number}: no source URL, unverified")
    if low is None and high is None and sheet != "Employment_rules":
        warnings.append(f"{sheet} row {number}: no amount")
    limits = {f.name: f.max_length for f in ReferenceRecord._meta.fields if f.max_length}
    fields = {k: v[: limits[k]] if k in limits and isinstance(v, str) else v for k, v in fields.items()}
    return {"kind": sheet, "worksheet": sheet, "row_number": number, "original": raw,
            "status": "Pending Review", **fields}


def parse_generic(sheet, rows, warnings):
    for number, raw in header_rows(rows):
        yield record(
            sheet, number, raw, warnings,
            name=first(raw, "name") or raw.get("description", ""),
            description=(raw.get("description") or raw.get("notes", ""))[:3000],
            authority=raw.get("authority", ""), jurisdiction=raw.get("jurisdiction", ""),
            business_type=general(first(raw, "business_type")), legal_structure=raw.get("legal_structure", ""),
            location=general(raw.get("location", ""), GENERAL_PLACES), industry=raw.get("industry", ""),
            category=raw.get("sub_category") or raw.get("category", ""),
            minimum=parse_number(first(raw, "minimum")), typical=parse_number(first(raw, "typical")),
            maximum=parse_number(first(raw, "maximum")), unit=raw.get("unit", ""),
            source=raw.get("source", ""), source_url=first(raw, "source_url"),
            effective_date=parse_date(first(raw, "effective_date")),
            data_quality=raw.get("data_quality") or raw.get("confidence", ""),
            review_flags=raw.get("review_flags", ""),
            external_key=f"{sheet}|{raw.get('id') or '|'.join([first(raw, 'name'), raw.get('location', ''), raw.get('unit', '')]).lower()}",
        )


def parse_items(sheet, rows, warnings):
    for entry in parse_generic(sheet, rows, warnings):
        if entry:
            # Workbook places its source as a description such as a shop or guide name.
            if entry["location"].lower().startswith("nepal"):
                entry["location"] = ""
            yield entry


def parse_registration(sheet, rows, warnings):
    if "fee_id" not in [slug(c) for c in rows[0]]:
        yield from parse_generic(sheet, rows, warnings)
        return
    for number, raw in header_rows(rows):
        activity = raw.get("permit_or_activity", "")
        entity = raw.get("entity_type", "")
        slab = ""
        if raw.get("capital_min_npr") or raw.get("capital_max_npr"):
            top = raw.get("capital_max_npr")
            slab = f"Capital NPR {raw.get('capital_min_npr') or 0} to {top or 'no upper limit'}"
        extra = ""
        if raw.get("extra_rate_npr"):
            extra = (f"Plus NPR {raw['extra_rate_npr']} per NPR {raw.get('extra_rate_per_npr')} "
                     f"above NPR {raw.get('extra_applies_above_npr')}")
        parts = [raw.get("sub_category"), activity or entity, raw.get("application_type"), slab]
        authority = raw.get("authority", "")
        location = "Kathmandu Metropolitan City" if "(KMC)" in authority else ""
        fee = parse_number(raw.get("fee_npr"))
        low = fee if fee is not None else parse_number(raw.get("fee_min_npr"))
        high = fee if fee is not None else parse_number(raw.get("fee_max_npr"))
        yield record(
            sheet, number, raw, warnings,
            name=" - ".join(p for p in parts if p),
            description=". ".join(x for x in (raw.get("fee_basis"), slab, extra, raw.get("frequency")) if x),
            authority=authority, jurisdiction=raw.get("authority_level", ""),
            legal_structure=general(entity) if entity not in (activity, "Private/Public Limited Company") else
            ("Company" if "Company" in entity else ""),
            location=location, category=raw.get("sub_category", ""), minimum=low, maximum=high,
            unit="NPR", source=authority, source_url=raw.get("source_url", ""),
            data_quality=raw.get("confidence", ""), external_key=f"{sheet}|{raw.get('fee_id')}",
        )


def parse_premises(sheet, rows, warnings):
    for number, raw in header_rows(rows):
        low, high = parse_number(raw.get("low")), parse_number(raw.get("high"))
        unit = raw.get("unit", "")
        if unit.startswith("share of"):
            unit = "% of" + unit[len("share of"):]
            low, high = (None if v is None else v * 100 for v in (low, high))
        url = raw.get("source_url") or raw.get("source", "")
        yield record(
            sheet, number, raw, warnings, name=first(raw, "name"), description=raw.get("notes", ""),
            location=general(raw.get("location", ""), GENERAL_PLACES), category=raw.get("category", ""),
            minimum=low, maximum=high, unit=unit, source=raw.get("source", ""), source_url=url,
            data_quality="Secondary", review_flags=raw.get("review_flags", ""),
            external_key=f"{sheet}|{first(raw, 'name')}|{raw.get('location', '')}".lower(),
        )


def parse_employment(sheet, rows, warnings):
    """The workbook holds several tables, each introduced by its own header row."""
    if "name" in [slug(c) for c in rows[0]] or "rule" in [slug(c) for c in rows[0]]:
        yield from parse_generic(sheet, rows, warnings)
        return
    mode = None
    for number, values in enumerate(rows, 1):
        cells = [text(v) for v in values] + [""] * 9
        if not any(cells):
            mode = None
            continue
        head = (cells[0], cells[1])
        if head == ("Category", "Item"):
            mode = "rules"
        elif head == ("Role / sector", "Industry"):
            mode = "salary"
        elif head == ("Role", "Net per month (USD)"):
            mode = "usd"
        elif head == ("Pay type", "Basic (NPR)"):
            mode = "wage"
        elif mode:
            raw = {f"column_{i + 1}": v for i, v in enumerate(cells[:9]) if v}
            common = {"source_url": "", "data_quality": "Secondary"}
            if mode == "rules":
                category, item, value, unit, notes, source = cells[:6]
                amount = parse_number(value)
                if amount is not None and unit.startswith("%") and amount <= 1:
                    amount *= 100
                if amount is None and value:
                    unit = f"{value} {unit}".strip()
                yield record(sheet, number, raw, warnings, name=item, category=category, description=notes,
                             minimum=amount, maximum=amount, unit=unit, source=source,
                             external_key=f"{sheet}|{category}|{item}".lower(), **common)
            elif mode == "salary":
                role, industry, measure, _, monthly, _, source, link, notes = cells[:9]
                amount = parse_number(monthly)
                common["source_url"] = link
                yield record(sheet, number, raw, warnings, name=f"Salary estimate - {role} - {measure}",
                             category="Salary benchmark", industry=industry, description=notes,
                             minimum=amount, maximum=amount, unit="NPR / month", source=source,
                             external_key=f"{sheet}|salary|{role}|{measure}".lower(), **common)
            elif mode == "usd":
                role, value, source = cells[:3]
                amount = parse_number(value)
                yield record(sheet, number, raw, warnings, name=f"Salary estimate (USD) - {role}",
                             category="Salary benchmark", minimum=amount, maximum=amount,
                             unit="USD net / month", source=source,
                             external_key=f"{sheet}|usd|{role}".lower(), **common)
            else:
                pay, basic, allowance, total, effective, source = cells[:6]
                amount = parse_number(total)
                yield record(sheet, number, raw, warnings, name=f"Statutory minimum remuneration - {pay}",
                             category="Minimum wage",
                             description=f"Basic {basic or '-'} + dearness allowance {allowance or '-'}. Effective {effective}.",
                             minimum=amount, maximum=amount, unit="NPR", source=source,
                             external_key=f"{sheet}|minimum wage|{pay}".lower(), **common)


PARSERS = {"Items": parse_items, "Registration_fees": parse_registration,
           "Employment_rules": parse_employment, "Premises_rules": parse_premises}


def read_workbook(content, sheets=None):
    if len(content) > MAX_BYTES:
        raise ValueError("Maximum workbook size is 10 MB")
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if sum(i.file_size for i in archive.infolist()) > MAX_UNZIPPED:
                raise ValueError("Workbook expands to more than the allowed size")
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except (zipfile.BadZipFile, KeyError, OSError):
        raise ValueError("The file is not a readable .xlsx workbook")
    selected = [s for s in (sheets or workbook.sheetnames) if s in SHEETS and s in workbook.sheetnames]
    if not selected:
        raise ValueError("No supported sheets found. Expected: " + ", ".join(SHEETS))
    entries, warnings, seen = [], [], {}
    for sheet in selected:
        rows = []
        for values in workbook[sheet].iter_rows(values_only=True):
            rows.append(values)
            if len(rows) > MAX_ROWS:
                raise ValueError(f"{sheet} has more than {MAX_ROWS} rows")
        if not rows:
            warnings.append(f"{sheet}: sheet is empty")
            continue
        for entry in PARSERS[sheet](sheet, rows, warnings):
            if not entry:
                continue
            key = entry["external_key"]
            if key in seen:
                warnings.append(f"{sheet} row {entry['row_number']}: duplicate of row {seen[key]}")
                entry["external_key"] = f"{key}#{entry['row_number']}"[:300]
                entry["review_flags"] = ", ".join(x for x in (entry.get("review_flags"), "Duplicate in workbook") if x)[:255]
            else:
                seen[key] = entry["row_number"]
            entries.append(entry)
    return selected, entries, warnings


def compare(entries):
    """Split into new, changed and unchanged against the latest imported version of each row."""
    latest = {}
    keys = [e["external_key"] for e in entries]
    for item in ReferenceRecord.objects.filter(external_key__in=keys).order_by("id"):
        latest[item.external_key] = item
    new, changed, unchanged = [], [], []
    for entry in entries:
        previous = latest.get(entry["external_key"])
        if previous is None:
            new.append(entry)
        elif previous.original == entry["original"]:
            unchanged.append(entry)
        else:
            changed.append((entry, previous))
    return new, changed, unchanged


def jsonable(entry):
    return {k: (str(v) if isinstance(v, (Decimal, date)) else v) for k, v in entry.items()}


def spreadsheet(file, sheets=None, commit=False, user=None):
    selected, entries, warnings = read_workbook(file.read(MAX_BYTES + 1), sheets)
    new, changed, unchanged = compare(entries)
    for entry, previous in changed:
        warnings.insert(0, f"{entry['worksheet']} row {entry['row_number']}: differs from record #{previous.id} ({previous.status})")
    result = {
        "worksheets": selected,
        "total": len(entries),
        "new": len(new),
        "changed": len(changed),
        "unchanged": len(unchanged),
        "per_sheet": {s: sum(e["worksheet"] == s for e in entries) for s in selected},
        "warning_count": len(warnings),
        "warnings": warnings[:100],
    }
    if not commit:
        result["preview"] = [jsonable(e) for e in entries[:30]]
        return result
    fresh = new + [entry for entry, _ in changed]
    with transaction.atomic():
        batch = ImportBatch.objects.create(uploaded_by=user, filename=file.name[:255], worksheets=selected,
                                           total_rows=len(fresh), warnings=warnings[:500])
        ReferenceRecord.objects.bulk_create(ReferenceRecord(batch=batch, **entry) for entry in fresh)
        AuditLog.objects.create(actor=user, action="reference.import", target=str(batch.id),
                                detail={"imported": len(fresh), "unchanged": len(unchanged)})
    result.update(batch_id=batch.id, imported=len(fresh))
    return result
