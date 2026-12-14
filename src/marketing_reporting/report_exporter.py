
from __future__ import annotations

import csv
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from .metrics import CampaignSummary
from .reporting import CampaignReport

CSV_COLUMNS = (
    "record_type",
    "start_date",
    "end_date",
    "campaign",
    "record_count",
    "total_spend",
    "total_impressions",
    "total_clicks",
    "total_leads",
    "ctr_percent",
    "cpc",
    "cpl",
)

DECIMAL_PLACES = Decimal("0.01")

DECIMAL_NUMBER_FORMAT = "#,##0.00"
PERCENT_NUMBER_FORMAT = '0.00"%"'


def _prepare_output_path(
    file_path: str | Path,
    extension: str,
) -> Path:
    path = Path(file_path)

    if path.suffix.lower() != extension:
        raise ValueError(
            f"Output file must use {extension} extension."
        )

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    return path


def _format_decimal(
    value: Decimal | int | float | None,
) -> str:
    """Format a numeric report value to two decimal places."""

    if value is None:
        return ""

    rounded = Decimal(str(value)).quantize(
        DECIMAL_PLACES,
        rounding=ROUND_HALF_UP,
    )

    return f"{rounded:.2f}"


def _safe_spreadsheet_text(value: str) -> str:
    """Prevent campaign names from being interpreted as formulas."""

    if value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value

    return value


def _build_csv_row(
    record_type: str,
    report: CampaignReport,
    campaign: str,
    summary: CampaignSummary,
) -> dict[str, str | int]:
    return {
        "record_type": record_type,
        "start_date": report.start_date.isoformat(),
        "end_date": report.end_date.isoformat(),
        "campaign": _safe_spreadsheet_text(campaign),
        "record_count": summary.campaign_count,
        "total_spend": str(summary.total_spend),
        "total_impressions": summary.total_impressions,
        "total_clicks": summary.total_clicks,
        "total_leads": summary.total_leads,
        "ctr_percent": _format_decimal(summary.ctr_percent),
        "cpc": _format_decimal(summary.cpc),
        "cpl": _format_decimal(summary.cpl),
    }


def export_report_csv(
    report: CampaignReport,
    file_path: str | Path,
) -> Path:
    """Export overall and campaign-wise metrics to CSV."""

    output_path = _prepare_output_path(
        file_path,
        ".csv",
    )

    with output_path.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=CSV_COLUMNS,
        )

        writer.writeheader()

        writer.writerow(
            _build_csv_row(
                "overall",
                report,
                "",
                report.overall_summary,
            )
        )

        for item in report.campaigns:
            writer.writerow(
                _build_csv_row(
                    "campaign",
                    report,
                    item.campaign,
                    item.summary,
                )
            )

    return output_path


def _style_header(
    worksheet,
    row_number: int,
) -> None:
    for cell in worksheet[row_number]:
        cell.font = Font(
            bold=True,
            color="FFFFFF",
        )

        cell.fill = PatternFill(
            fill_type="solid",
            fgColor="1F4E78",
        )


def export_report_excel(
    report: CampaignReport,
    file_path: str | Path,
) -> Path:
    """Export campaign reporting data to a formatted Excel workbook."""

    output_path = _prepare_output_path(
        file_path,
        ".xlsx",
    )

    workbook = Workbook()

    workbook.properties.title = "Marketing Campaign Report"
    workbook.properties.subject = "Campaign Performance Analysis"

    # --------------------------------------------------
    # Worksheet 1: Overall Summary
    # --------------------------------------------------

    summary_sheet = workbook.active
    summary_sheet.title = "Summary"

    summary_sheet.merge_cells("A1:D1")

    summary_sheet["A1"] = "Marketing Campaign Report"
    summary_sheet["A1"].font = Font(
        bold=True,
        size=16,
        color="1F1F1F",
    )

    summary_sheet["A2"] = "Start Date"
    summary_sheet["B2"] = report.start_date
    summary_sheet["C2"] = "End Date"
    summary_sheet["D2"] = report.end_date

    summary_sheet["B2"].number_format = "yyyy-mm-dd"
    summary_sheet["D2"].number_format = "yyyy-mm-dd"

    summary_sheet["A4"] = "Overall Performance"
    summary_sheet["A4"].font = Font(
        bold=True,
        size=12,
    )

    summary_sheet["A5"] = "Metric"
    summary_sheet["B5"] = "Value"

    _style_header(summary_sheet, 5)

    overall = report.overall_summary

    summary_rows = (
        ("Record Count", overall.campaign_count),
        ("Total Spend", overall.total_spend),
        ("Total Impressions", overall.total_impressions),
        ("Total Clicks", overall.total_clicks),
        ("Total Leads", overall.total_leads),
        ("CTR (%)", overall.ctr_percent),
        ("CPC", overall.cpc),
        ("CPL", overall.cpl),
    )

    for row_number, (label, value) in enumerate(
        summary_rows,
        start=6,
    ):
        summary_sheet.cell(
            row=row_number,
            column=1,
            value=label,
        )

        summary_sheet.cell(
            row=row_number,
            column=2,
            value=value,
        )

    summary_sheet["B7"].number_format = DECIMAL_NUMBER_FORMAT
    summary_sheet["B11"].number_format = PERCENT_NUMBER_FORMAT
    summary_sheet["B12"].number_format = DECIMAL_NUMBER_FORMAT
    summary_sheet["B13"].number_format = DECIMAL_NUMBER_FORMAT

    summary_sheet.column_dimensions["A"].width = 25
    summary_sheet.column_dimensions["B"].width = 20
    summary_sheet.column_dimensions["C"].width = 15
    summary_sheet.column_dimensions["D"].width = 15

    summary_sheet.freeze_panes = "A5"

    # --------------------------------------------------
    # Worksheet 2: Campaign Performance
    # --------------------------------------------------

    campaign_sheet = workbook.create_sheet(
        title="Campaigns",
    )

    headers = (
        "Campaign",
        "Record Count",
        "Total Spend",
        "Impressions",
        "Clicks",
        "Leads",
        "CTR (%)",
        "CPC",
        "CPL",
    )

    campaign_sheet.append(headers)

    _style_header(campaign_sheet, 1)

    for item in report.campaigns:
        summary = item.summary

        campaign_sheet.append(
            (
                _safe_spreadsheet_text(item.campaign),
                summary.campaign_count,
                summary.total_spend,
                summary.total_impressions,
                summary.total_clicks,
                summary.total_leads,
                summary.ctr_percent,
                summary.cpc,
                summary.cpl,
            )
        )

    for row_number in range(
        2,
        campaign_sheet.max_row + 1,
    ):
        campaign_sheet.cell(
            row=row_number,
            column=3,
        ).number_format = DECIMAL_NUMBER_FORMAT

        campaign_sheet.cell(
            row=row_number,
            column=7,
        ).number_format = PERCENT_NUMBER_FORMAT

        campaign_sheet.cell(
            row=row_number,
            column=8,
        ).number_format = DECIMAL_NUMBER_FORMAT

        campaign_sheet.cell(
            row=row_number,
            column=9,
        ).number_format = DECIMAL_NUMBER_FORMAT

    widths = {
        "A": 28,
        "B": 16,
        "C": 18,
        "D": 18,
        "E": 14,
        "F": 14,
        "G": 14,
        "H": 14,
        "I": 14,
    }

    for column, width in widths.items():
        campaign_sheet.column_dimensions[column].width = width

    campaign_sheet.freeze_panes = "A2"

    campaign_sheet.auto_filter.ref = campaign_sheet.dimensions

    workbook.save(output_path)

    return output_path
