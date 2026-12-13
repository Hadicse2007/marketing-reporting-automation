
from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import psycopg

from .database import get_connection
from .report_exporter import (
    export_report_csv,
    export_report_excel,
)
from .reporting import generate_campaign_report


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

    print("\nMarketing Campaign Report Generated")
    print("-----------------------------------")
    print(f"Date range: {args.start_date} to {args.end_date}")
    print(f"Campaigns: {len(report.campaigns)}")
    print(f"Campaign records: {summary.campaign_count}")
    print(f"Total spend: {summary.total_spend}")
    print(f"Total impressions: {summary.total_impressions}")
    print(f"Total clicks: {summary.total_clicks}")
    print(f"Total leads: {summary.total_leads}")
    print(f"CTR: {summary.ctr_percent}")
    print(f"CPC: {summary.cpc}")
    print(f"CPL: {summary.cpl}")
    print(f"\nReport saved to: {exported_path.resolve()}")

    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "report":
            return _run_report(args)

    except (psycopg.Error, OSError, ValueError) as exc:
        print(
            f"Error: {exc}",
            file=sys.stderr,
        )
        return 1

    return 0
