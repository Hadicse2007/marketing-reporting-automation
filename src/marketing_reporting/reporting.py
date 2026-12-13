
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from psycopg import Connection

from .csv_importer import CampaignRecord
from .metrics import CampaignSummary, summarize_campaigns
from .repositories import CampaignRepository


@dataclass(frozen=True, slots=True)
class CampaignPerformance:
    campaign: str
    summary: CampaignSummary


@dataclass(frozen=True, slots=True)
class CampaignReport:
    start_date: date
    end_date: date
    overall_summary: CampaignSummary
    campaigns: tuple[CampaignPerformance, ...]


def _validate_date_range(
    start_date: date,
    end_date: date,
) -> None:
    if start_date > end_date:
        raise ValueError(
            "start_date cannot be after end_date."
        )


def build_campaign_report(
    records: Iterable[CampaignRecord],
    start_date: date,
    end_date: date,
) -> CampaignReport:
    """Build an aggregate report from campaign records."""

    _validate_date_range(start_date, end_date)

    campaign_records = tuple(records)

    grouped_records: dict[str, list[CampaignRecord]] = {}

    for record in campaign_records:
        if not start_date <= record.date <= end_date:
            raise ValueError(
                "Campaign record date falls outside the reporting range."
            )

        grouped_records.setdefault(
            record.campaign,
            [],
        ).append(record)

    campaign_performance = tuple(
        CampaignPerformance(
            campaign=campaign,
            summary=summarize_campaigns(group),
        )
        for campaign, group in sorted(grouped_records.items())
    )

    return CampaignReport(
        start_date=start_date,
        end_date=end_date,
        overall_summary=summarize_campaigns(campaign_records),
        campaigns=campaign_performance,
    )


def generate_campaign_report(
    conn: Connection,
    start_date: date,
    end_date: date,
) -> CampaignReport:
    """Retrieve campaign records and generate a date-range report."""

    _validate_date_range(start_date, end_date)

    records = CampaignRepository.list_by_date_range(
        conn,
        start_date,
        end_date,
    )

    return build_campaign_report(
        records,
        start_date,
        end_date,
    )
