from __future__ import annotations

import csv
from datetime import date
from decimal import Decimal
from pathlib import Path

from marketing_reporting.csv_importer import read_campaign_csv
from marketing_reporting.report_exporter import export_report_csv
from marketing_reporting.reporting import build_campaign_report

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_CSV = PROJECT_ROOT / "data" / "week5_sample_campaigns.csv"


def test_sample_campaign_data_matches_manual_totals(
    tmp_path: Path,
) -> None:
    imported = read_campaign_csv(SAMPLE_CSV)

    assert imported.total_rows == 6
    assert imported.accepted_count == 6
    assert imported.rejected_count == 0

    report = build_campaign_report(
        imported.valid_records,
        date(2026, 11, 1),
        date(2026, 11, 3),
    )
    summary = report.overall_summary

    # Independently calculated from the six sample CSV rows.
    assert summary.total_spend == Decimal("561.75")
    assert summary.total_impressions == 27_700
    assert summary.total_clicks == 1_215
    assert summary.total_leads == 105
    assert summary.ctr_percent == (
        Decimal("1215") / Decimal("27700") * Decimal("100")
    )
    assert summary.cpc == Decimal("561.75") / Decimal("1215")
    assert summary.cpl == Decimal("5.35")

    output = export_report_csv(
        report,
        tmp_path / "sample_campaign_report.csv",
    )

    with output.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as csv_file:
        rows = list(csv.DictReader(csv_file))

    assert rows[0]["total_spend"] == "561.75"
    assert rows[0]["total_impressions"] == "27700"
    assert rows[0]["total_clicks"] == "1215"
    assert rows[0]["total_leads"] == "105"
    assert rows[0]["ctr_percent"] == "4.39"
    assert rows[0]["cpc"] == "0.46"
    assert rows[0]["cpl"] == "5.35"
