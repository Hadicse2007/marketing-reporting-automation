
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

REQUIRED_COLUMNS = (
    "date",
    "campaign",
    "spend",
    "impressions",
    "clicks",
    "leads",
)


@dataclass(frozen=True, slots=True)
class CampaignRecord:
    date: date
    campaign: str
    spend: Decimal
    impressions: int
    clicks: int
    leads: int
    source_row_number: int | None = None


@dataclass(frozen=True, slots=True)
class RejectedRow:
    row_number: int
    values: dict[str, str | None]
    errors: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ImportResult:
    source: Path
    total_rows: int
    valid_records: tuple[CampaignRecord, ...]
    rejected_rows: tuple[RejectedRow, ...]

    @property
    def accepted_count(self) -> int:
        return len(self.valid_records)

    @property
    def rejected_count(self) -> int:
        return len(self.rejected_rows)


def _required_text(
    row: dict[str, str | None], column: str
) -> str:
    value = row.get(column)

    if value is None or not value.strip():
        raise ValueError(f"{column} is required.")

    return value.strip()


def _parse_date(value: str) -> date:
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(
            "date must use YYYY-MM-DD format."
        ) from exc

    if parsed.isoformat() != value:
        raise ValueError(
            "date must use YYYY-MM-DD format."
        )

    return parsed


def _parse_spend(value: str) -> Decimal:
    try:
        parsed = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(
            "spend must be a valid decimal number."
        ) from exc

    if not parsed.is_finite():
        raise ValueError(
            "spend must be a finite decimal number."
        )

    if parsed < 0:
        raise ValueError("spend cannot be negative.")

    return parsed


def _parse_non_negative_integer(
    value: str, column: str
) -> int:
    if not re.fullmatch(r"[+-]?\d+", value):
        raise ValueError(
            f"{column} must be a non-negative integer."
        )

    parsed = int(value)

    if parsed < 0:
        raise ValueError(
            f"{column} cannot be negative."
        )

    return parsed


def _validate_row(
    row: dict[str, str | None],
    row_number: int,
    has_extra_fields: bool,
) -> CampaignRecord | RejectedRow:

    values = {
        column: row.get(column)
        for column in REQUIRED_COLUMNS
    }

    errors: list[str] = []

    if has_extra_fields:
        errors.append(
            "row contains more values than the header."
        )

    try:
        campaign_date = _parse_date(
            _required_text(values, "date")
        )
    except ValueError as exc:
        errors.append(str(exc))
        campaign_date = None

    try:
        campaign = _required_text(values, "campaign")
    except ValueError as exc:
        errors.append(str(exc))
        campaign = None

    try:
        spend = _parse_spend(
            _required_text(values, "spend")
        )
    except ValueError as exc:
        errors.append(str(exc))
        spend = None

    counts: dict[str, int | None] = {}

    for column in ("impressions", "clicks", "leads"):
        try:
            counts[column] = _parse_non_negative_integer(
                _required_text(values, column),
                column,
            )
        except ValueError as exc:
            errors.append(str(exc))
            counts[column] = None

    if errors:
        return RejectedRow(
            row_number=row_number,
            values=values,
            errors=tuple(errors),
        )

    assert campaign_date is not None
    assert campaign is not None
    assert spend is not None
    assert counts["impressions"] is not None
    assert counts["clicks"] is not None
    assert counts["leads"] is not None

    return CampaignRecord(
        date=campaign_date,
        campaign=campaign,
        spend=spend,
        impressions=counts["impressions"],
        clicks=counts["clicks"],
        leads=counts["leads"],
        source_row_number=row_number,
    )


def read_campaign_csv(
    file_path: str | Path,
) -> ImportResult:

    source = Path(file_path)

    if not source.exists():
        raise FileNotFoundError(
            f"Campaign CSV file not found: {source}"
        )

    if not source.is_file():
        raise ValueError(
            f"Campaign CSV path is not a file: {source}"
        )

    valid_records: list[CampaignRecord] = []
    rejected_rows: list[RejectedRow] = []
    total_rows = 0

    try:
        with source.open(
            "r",
            encoding="utf-8-sig",
            newline="",
        ) as csv_file:

            reader = csv.DictReader(
                csv_file,
                strict=True,
            )

            headers = reader.fieldnames

            if headers is None:
                raise ValueError(
                    "CSV file is empty or missing its header row."
                )

            normalized_headers = [
                header.strip() if header else ""
                for header in headers
            ]

            if any(not header for header in normalized_headers):
                raise ValueError(
                    "CSV contains a blank column name."
                )

            duplicates = sorted({
                header
                for header in normalized_headers
                if normalized_headers.count(header) > 1
            })

            if duplicates:
                raise ValueError(
                    "CSV contains duplicate column names: "
                    + ", ".join(duplicates)
                )

            missing = [
                column
                for column in REQUIRED_COLUMNS
                if column not in normalized_headers
            ]

            unexpected = [
                column
                for column in normalized_headers
                if column not in REQUIRED_COLUMNS
            ]

            if missing or unexpected:
                details = []

                if missing:
                    details.append(
                        f"missing columns: {', '.join(missing)}"
                    )

                if unexpected:
                    details.append(
                        f"unexpected columns: {', '.join(unexpected)}"
                    )

                raise ValueError(
                    "CSV header does not match expected columns ("
                    + "; ".join(details)
                    + ")."
                )

            reader.fieldnames = normalized_headers

            for row in reader:
                total_rows += 1

                result = _validate_row(
                    row=row,
                    row_number=reader.line_num,
                    has_extra_fields=None in row,
                )

                if isinstance(result, CampaignRecord):
                    valid_records.append(result)
                else:
                    rejected_rows.append(result)

    except csv.Error as exc:
        raise ValueError(
            f"Invalid CSV format: {exc}"
        ) from exc

    except UnicodeDecodeError as exc:
        raise ValueError(
            "Campaign CSV must use UTF-8 encoding."
        ) from exc

    return ImportResult(
        source=source,
        total_rows=total_rows,
        valid_records=tuple(valid_records),
        rejected_rows=tuple(rejected_rows),
    )
