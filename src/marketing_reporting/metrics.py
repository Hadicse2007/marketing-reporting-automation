
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from marketing_reporting.csv_importer import CampaignRecord


@dataclass(frozen=True, slots=True)
class CampaignMetrics:
    date: date
    campaign: str
    spend: Decimal
    impressions: int
    clicks: int
    leads: int
    ctr_percent: Decimal | None
    cpc: Decimal | None
    cpl: Decimal | None


@dataclass(frozen=True, slots=True)
class CampaignSummary:
    campaign_count: int
    total_spend: Decimal
    total_impressions: int
    total_clicks: int
    total_leads: int
    ctr_percent: Decimal | None
    cpc: Decimal | None
    cpl: Decimal | None


def _validate_record(record: CampaignRecord) -> None:
    if not isinstance(record, CampaignRecord):
        raise TypeError("Expected a CampaignRecord instance.")

    if not isinstance(record.spend, Decimal):
        raise TypeError("Campaign spend must be a Decimal.")

    if not record.spend.is_finite():
        raise ValueError("Campaign spend must be finite.")

    if record.spend < 0:
        raise ValueError("Campaign spend cannot be negative.")

    for field in ("impressions", "clicks", "leads"):
        value = getattr(record, field)

        if type(value) is not int:
            raise TypeError(
                f"Campaign {field} must be an integer."
            )

        if value < 0:
            raise ValueError(
                f"Campaign {field} cannot be negative."
            )


def _calculate_ctr(
    clicks: int,
    impressions: int,
) -> Decimal | None:
    if impressions == 0:
        return None

    return (
        Decimal(clicks)
        / Decimal(impressions)
        * Decimal("100")
    )


def _calculate_cost_per_result(
    spend: Decimal,
    results: int,
) -> Decimal | None:
    if results == 0:
        return None

    return spend / Decimal(results)


def calculate_campaign_metrics(
    record: CampaignRecord,
) -> CampaignMetrics:
    _validate_record(record)

    return CampaignMetrics(
        date=record.date,
        campaign=record.campaign,
        spend=record.spend,
        impressions=record.impressions,
        clicks=record.clicks,
        leads=record.leads,
        ctr_percent=_calculate_ctr(
            record.clicks,
            record.impressions,
        ),
        cpc=_calculate_cost_per_result(
            record.spend,
            record.clicks,
        ),
        cpl=_calculate_cost_per_result(
            record.spend,
            record.leads,
        ),
    )


def summarize_campaigns(
    records: Iterable[CampaignRecord],
) -> CampaignSummary:
    campaign_count = 0
    total_spend = Decimal("0")
    total_impressions = 0
    total_clicks = 0
    total_leads = 0

    for record in records:
        _validate_record(record)

        campaign_count += 1
        total_spend += record.spend
        total_impressions += record.impressions
        total_clicks += record.clicks
        total_leads += record.leads

    return CampaignSummary(
        campaign_count=campaign_count,
        total_spend=total_spend,
        total_impressions=total_impressions,
        total_clicks=total_clicks,
        total_leads=total_leads,
        ctr_percent=_calculate_ctr(
            total_clicks,
            total_impressions,
        ),
        cpc=_calculate_cost_per_result(
            total_spend,
            total_clicks,
        ),
        cpl=_calculate_cost_per_result(
            total_spend,
            total_leads,
        ),
    )
