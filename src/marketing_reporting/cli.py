
from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import psycopg

from .database import get_connection
from .import_service import CampaignImportService
from .logging_config import configure_logging
from .report_exporter import (
    export_report_csv,
    export_report_excel,
)
from .reporting import generate_campaign_report
from .repositories import RejectionRepository

logger = logging.getLogger(__name__)


def _format_metric(
    value: Decimal | None,
    suffix: str = "",
) -> str:
    if value is None:
        return "N/A"

    rounded = value.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )

    return f"{rounded:.2f}{suffix}"


def _parse_date(value: str) -> date:
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            "Date must use YYYY-MM-DD format."
        ) from exc

    if parsed.isoformat() != value:
        raise argparse.ArgumentTypeError(
            "Date must use YYYY-MM-DD format."
        )

    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="marketing-reporting",
        description="Marketing Campaign Reporting CLI.",
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )

    report_parser = subparsers.add_parser(
        "report",
        help="Generate a campaign performance report.",
    )

    report_parser.add_argument(
        "--start-date",
        required=True,
        type=_parse_date,
        help="Reporting start date (YYYY-MM-DD).",
    )

    report_parser.add_argument(
        "--end-date",
        required=True,
        type=_parse_date,
        help="Reporting end date (YYYY-MM-DD).",
    )

    report_parser.add_argument(
        "--format",
        choices=("csv", "excel"),
        default="excel",
        help="Export format (default: excel).",
    )

    report_parser.add_argument(
        "--output",
        type=Path,
        help="Optional output file path.",
    )

    import_parser = subparsers.add_parser(
        "import",
        help="Validate and import a campaign CSV file.",
    )
    import_parser.add_argument(
        "csv_file",
        type=Path,
        help="Path to the campaign CSV file.",
    )
    import_parser.add_argument(
        "--show-rejections",
        action="store_true",
        help="Display each rejected source row and its validation errors.",
    )

    return parser


def _default_output_path(
    start_date: date,
    end_date: date,
    file_format: str,
) -> Path:
    extension = ".csv" if file_format == "csv" else ".xlsx"

    filename = (
        f"campaign_report_{start_date.isoformat()}_"
        f"{end_date.isoformat()}{extension}"
    )

    return Path("reports") / filename


def _run_import(args: argparse.Namespace) -> int:
    outcome = CampaignImportService().import_file(args.csv_file)

    status = (
        "Duplicate skipped; existing batch reused"
        if outcome.is_duplicate
        else "Imported"
    )

    logger.info(
        "Campaign CSV import command completed: "
        "batch_id=%d duplicate=%s total_rows=%d "
        "accepted_rows=%d rejected_rows=%d",
        outcome.batch_id,
        outcome.is_duplicate,
        outcome.total_rows,
        outcome.accepted_rows,
        outcome.rejected_rows,
    )

    print("\nCampaign CSV Import Completed")
    print("------------------------------")
    print(f"Status: {status}")
    print(f"Batch ID: {outcome.batch_id}")
    print(f"File: {outcome.source_filename}")
    print(f"Rows processed: {outcome.total_rows}")
    print(f"Accepted rows: {outcome.accepted_rows}")
    print(f"Rejected rows: {outcome.rejected_rows}")

    if args.show_rejections and outcome.rejected_rows:
        with get_connection() as conn:
            rejected_rows = RejectionRepository.list_by_batch(
                conn,
                outcome.batch_id,
            )

        print("\nRejected row details:")
        for rejected in rejected_rows:
            errors = "; ".join(rejected.errors)
            print(f"  Row {rejected.row_number}: {errors}")

    elif outcome.rejected_rows:
        print(
            "Use --show-rejections to display row numbers "
            "and validation reasons."
        )

    return 0


def _run_report(args: argparse.Namespace) -> int:
    if args.start_date > args.end_date:
        raise ValueError(
            "start_date cannot be after end_date."
        )

    output_path = args.output or _default_output_path(
        args.start_date,
        args.end_date,
        args.format,
    )
    logger.info(
        "Generating campaign report: "
        "start_date=%s end_date=%s format=%s",
        args.start_date,
        args.end_date,
        args.format,
    )

    with get_connection() as conn:
        report = generate_campaign_report(
            conn,
            args.start_date,
            args.end_date,
        )

    if args.format == "csv":
        exported_path = export_report_csv(
            report,
            output_path,
        )
    else:
        exported_path = export_report_excel(
            report,
            output_path,
        )

    summary = report.overall_summary

    logger.info(
        "Campaign report generated successfully: "
        "campaigns=%d records=%d output=%s",
        len(report.campaigns),
        summary.campaign_count,
        exported_path,
    )

    print("\nMarketing Campaign Report Generated")
    print("-----------------------------------")
    print(f"Date range: {args.start_date} to {args.end_date}")
    print(f"Campaigns: {len(report.campaigns)}")
    print(f"Campaign records: {summary.campaign_count}")
    print(f"Total spend: {summary.total_spend}")
    print(f"Total impressions: {summary.total_impressions}")
    print(f"Total clicks: {summary.total_clicks}")
    print(f"Total leads: {summary.total_leads}")
    print(
        f"CTR: {_format_metric(summary.ctr_percent, '%')}"
    )
    print(f"CPC: {_format_metric(summary.cpc)}")
    print(f"CPL: {_format_metric(summary.cpl)}")
    print(f"\nReport saved to: {exported_path.resolve()}")

    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if argv is None:
            configure_logging()

        logger.info(
            "CLI command started: %s",
            args.command,
        )

        if args.command == "import":
            exit_code = _run_import(args)
        elif args.command == "report":
            exit_code = _run_report(args)
        else:
            return 2

        logger.info(
            "CLI command completed: %s",
            args.command,
        )

        return exit_code

    except (
        psycopg.Error,
        OSError,
        RuntimeError,
        ValueError,
    ) as exc:
        logger.error(
            "CLI command failed: %s",
            exc,
        )

        print(
            f"Error: {exc}",
            file=sys.stderr,
        )

        return 1

    return 0
