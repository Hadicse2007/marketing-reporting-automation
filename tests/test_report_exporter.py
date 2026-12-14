
import csv
from datetime import date
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from marketing_reporting.csv_importer import CampaignRecord
from marketing_reporting.report_exporter import (
    export_report_csv,
    export_report_excel,
)
from marketing_reporting.reporting import build_campaign_report


def create_sample_report():
    records = (
        CampaignRecord(
            date=date(2026, 12, 1),
            campaign="Alpha",
            spend=Decimal("10.00"),
            impressions=100,
            clicks=10,
            leads=1,
            source_row_number=2,
        ),
        CampaignRecord(
            date=date(2026, 12, 2),
            campaign="Alpha",
            spend=Decimal("90.00"),
            impressions=900,
            clicks=90,
            leads=90,
            source_row_number=3,
        ),
        CampaignRecord(
            date=date(2026, 12, 2),
            campaign="Beta",
            spend=Decimal("50.00"),
            impressions=1000,
            clicks=50,
            leads=10,
            source_row_number=4,
        ),
    )

    return build_campaign_report(
        records,
        date(2026, 12, 1),
        date(2026, 12, 2),
    )


def test_exports_overall_and_campaign_data_to_csv(
    tmp_path,
) -> None:
    report = create_sample_report()

    output_path = tmp_path / "reports" / "campaign_report.csv"

    result = export_report_csv(
        report,
        output_path,
    )

    assert result == output_path
    assert output_path.exists()

    with output_path.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as csv_file:

        rows = list(
            csv.DictReader(csv_file)
        )

    assert len(rows) == 3

    assert rows[0]["record_type"] == "overall"
    assert rows[0]["total_spend"] == "150.00"
    assert rows[0]["total_impressions"] == "2000"
    assert rows[0]["total_clicks"] == "150"
    assert rows[0]["total_leads"] == "101"
    assert rows[0]["ctr_percent"] == "7.50"

    assert rows[1]["campaign"] == "Alpha"
    assert rows[2]["campaign"] == "Beta"


def test_exports_formatted_excel_workbook(
    tmp_path,
) -> None:
    report = create_sample_report()

    output_path = tmp_path / "campaign_report.xlsx"

    result = export_report_excel(
        report,
        output_path,
    )

    assert result == output_path
    assert output_path.exists()

    workbook = load_workbook(
        output_path,
        data_only=True,
    )

    assert workbook.sheetnames == [
        "Summary",
        "Campaigns",
    ]

    summary_sheet = workbook["Summary"]

    assert summary_sheet["A1"].value == (
        "Marketing Campaign Report"
    )

    assert summary_sheet["B7"].value == 150
    assert summary_sheet["B8"].value == 2000
    assert summary_sheet["B11"].value == 7.5

    campaign_sheet = workbook["Campaigns"]

    assert campaign_sheet["A2"].value == "Alpha"
    assert campaign_sheet["A3"].value == "Beta"

    assert campaign_sheet["C2"].value == 100
    assert campaign_sheet["G2"].value == 10

    assert campaign_sheet.freeze_panes == "A2"


def test_exports_empty_report(
    tmp_path,
) -> None:
    report = build_campaign_report(
        (),
        date(2026, 12, 1),
        date(2026, 12, 31),
    )

    csv_path = export_report_csv(
        report,
        tmp_path / "empty.csv",
    )

    excel_path = export_report_excel(
        report,
        tmp_path / "empty.xlsx",
    )

    assert csv_path.exists()
    assert excel_path.exists()

    with csv_path.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as csv_file:

        rows = list(csv.DictReader(csv_file))

    assert len(rows) == 1
    assert rows[0]["record_type"] == "overall"
    assert rows[0]["ctr_percent"] == ""


@pytest.mark.parametrize(
    ("exporter", "filename"),
    [
        (export_report_csv, "report.xlsx"),
        (export_report_excel, "report.csv"),
    ],
)
def test_rejects_wrong_file_extension(
    tmp_path,
    exporter,
    filename,
) -> None:
    report = create_sample_report()

    with pytest.raises(
        ValueError,
        match="Output file must use",
    ):
        exporter(
            report,
            tmp_path / filename,
        )


def test_prevents_csv_formula_injection(
    tmp_path,
) -> None:
    report = build_campaign_report(
        (
            CampaignRecord(
                date=date(2026, 12, 1),
                campaign="=1+1",
                spend=Decimal("10.00"),
                impressions=100,
                clicks=10,
                leads=1,
                source_row_number=2,
            ),
        ),
        date(2026, 12, 1),
        date(2026, 12, 1),
    )

    output_path = export_report_csv(
        report,
        tmp_path / "safe.csv",
    )

    with output_path.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as csv_file:

        rows = list(csv.DictReader(csv_file))

    assert rows[1]["campaign"] == "'=1+1"
