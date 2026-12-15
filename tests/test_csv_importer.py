from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from marketing_reporting.csv_importer import read_campaign_csv

HEADER = "date,campaign,spend,impressions,clicks,leads\n"


def write_csv(tmp_path: Path, content: str) -> Path:
    path = tmp_path / "campaigns.csv"
    path.write_text(
        content,
        encoding="utf-8",
        newline="",
    )
    return path


def test_reads_valid_campaign_row(tmp_path: Path) -> None:
    path = write_csv(
        tmp_path,
        HEADER + "2026-11-01,Search - Product A,240.00,8000,520,42\n",
    )

    result = read_campaign_csv(path)

    assert result.total_rows == 1
    assert result.accepted_count == 1
    assert result.rejected_count == 0
    assert result.valid_records[0].date == date(2026, 11, 1)
    assert result.valid_records[0].spend == Decimal("240.00")
    assert result.valid_records[0].clicks == 520


def test_reports_multiple_invalid_values_in_one_row(
    tmp_path: Path,
) -> None:
    path = write_csv(
        tmp_path,
        HEADER + "not-a-date,, -5,-1,-2,-3\n",
    )

    result = read_campaign_csv(path)

    assert result.total_rows == 1
    assert result.accepted_count == 0
    assert result.rejected_count == 1
    assert result.rejected_rows[0].row_number == 2
    assert len(result.rejected_rows[0].errors) == 6


def test_rejects_invalid_numeric_values(
    tmp_path: Path,
) -> None:
    path = write_csv(
        tmp_path,
        HEADER + "2026-11-01,Campaign,abc,1.5,nope,2\n",
    )

    result = read_campaign_csv(path)

    assert result.rejected_count == 1
    assert len(result.rejected_rows[0].errors) == 3


def test_rejects_missing_header_column(
    tmp_path: Path,
) -> None:
    path = write_csv(
        tmp_path,
        "date,campaign,spend,impressions,clicks\n"
        "2026-11-01,Campaign,10,100,5\n",
    )

    with pytest.raises(ValueError, match="missing columns: leads"):
        read_campaign_csv(path)


def test_rejects_duplicate_header_columns(
    tmp_path: Path,
) -> None:
    path = write_csv(
        tmp_path,
        "date,campaign,spend,impressions,clicks,leads,leads\n",
    )

    with pytest.raises(ValueError, match="duplicate column names: leads"):
        read_campaign_csv(path)


def test_rejects_row_with_extra_values(
    tmp_path: Path,
) -> None:
    path = write_csv(
        tmp_path,
        HEADER + "2026-11-01,Campaign,10,100,5,2,unexpected\n",
    )

    result = read_campaign_csv(path)

    assert result.rejected_count == 1
    assert (
        "row contains more values than the header."
        in result.rejected_rows[0].errors
    )


def test_rejects_row_with_missing_values(
    tmp_path: Path,
) -> None:
    path = write_csv(
        tmp_path,
        HEADER + "2026-11-01,Campaign,10,100,5\n",
    )

    result = read_campaign_csv(path)

    assert result.rejected_count == 1
    assert "leads is required." in result.rejected_rows[0].errors


def test_supports_utf8_bom(tmp_path: Path) -> None:
    path = tmp_path / "campaigns.csv"

    path.write_text(
        HEADER + "2026-11-01,Campaign,10,100,5,2\n",
        encoding="utf-8-sig",
        newline="",
    )

    result = read_campaign_csv(path)

    assert result.accepted_count == 1


def test_header_only_file_returns_empty_result(
    tmp_path: Path,
) -> None:
    path = write_csv(tmp_path, HEADER)

    result = read_campaign_csv(path)

    assert result.total_rows == 0
    assert result.accepted_count == 0
    assert result.rejected_count == 0


def test_empty_file_raises_clear_error(
    tmp_path: Path,
) -> None:
    path = write_csv(tmp_path, "")

    with pytest.raises(ValueError, match="empty or missing its header"):
        read_campaign_csv(path)


def test_missing_file_raises_file_not_found(
    tmp_path: Path,
) -> None:
    with pytest.raises(
        FileNotFoundError,
        match="Campaign CSV file not found",
    ):
        read_campaign_csv(tmp_path / "missing.csv")


def test_sample_campaign_csv_contains_valid_records() -> None:
    project_root = Path(__file__).resolve().parents[1]
    sample_path = project_root / "data" / "week5_sample_campaigns.csv"

    result = read_campaign_csv(sample_path)

    assert result.total_rows == 6
    assert result.accepted_count == 6
    assert result.rejected_count == 0

def test_preserves_original_source_row_number(
    tmp_path: Path,
) -> None:
    path = tmp_path / "campaigns.csv"

    path.write_text(
        HEADER
        + "invalid-date,Campaign A,10,100,5,2\n"
        + "2026-11-02,Campaign B,20,200,10,4\n",
        encoding="utf-8",
    )

    result = read_campaign_csv(path)

    assert result.rejected_rows[0].row_number == 2
    assert result.valid_records[0].source_row_number == 3