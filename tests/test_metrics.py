
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from marketing_reporting.csv_importer import CampaignRecord
from marketing_reporting.metrics import (
    calculate_campaign_metrics,
    summarize_campaigns,
)


def make_campaign(
    *,
    spend: Decimal = Decimal("100.00"),
    impressions: int = 1000,
    clicks: int = 100,
    leads: int = 10,
) -> CampaignRecord:
    return CampaignRecord(
        date=date(2026, 11, 1),
        campaign="Test Campaign",
        spend=spend,
        impressions=impressions,
        clicks=clicks,
        leads=leads,
    )


def test_calculates_individual_campaign_metrics() -> None:
    record = make_campaign()

    result = calculate_campaign_metrics(record)

    assert result.ctr_percent == Decimal("10.0")
    assert result.cpc == Decimal("1.00")
    assert result.cpl == Decimal("10.00")


def test_handles_zero_denominators() -> None:
    record = make_campaign(
        spend=Decimal("0"),
        impressions=0,
        clicks=0,
        leads=0,
    )

    result = calculate_campaign_metrics(record)

    assert result.ctr_percent is None
    assert result.cpc is None
    assert result.cpl is None


def test_calculates_aggregate_metrics() -> None:
    campaigns = [
        make_campaign(
            spend=Decimal("100"),
            impressions=1000,
            clicks=100,
            leads=10,
        ),
        make_campaign(
            spend=Decimal("300"),
            impressions=9000,
            clicks=90,
            leads=30,
        ),
    ]

    result = summarize_campaigns(campaigns)

    assert result.campaign_count == 2
    assert result.total_spend == Decimal("400")
    assert result.total_impressions == 10000
    assert result.total_clicks == 190
    assert result.total_leads == 40

    assert result.ctr_percent == Decimal("1.90")
    assert result.cpc == Decimal("400") / Decimal("190")
    assert result.cpl == Decimal("10")


def test_empty_campaign_list_returns_zero_totals() -> None:
    result = summarize_campaigns([])

    assert result.campaign_count == 0
    assert result.total_spend == Decimal("0")
    assert result.total_impressions == 0
    assert result.total_clicks == 0
    assert result.total_leads == 0

    assert result.ctr_percent is None
    assert result.cpc is None
    assert result.cpl is None


@pytest.mark.parametrize(
    ("field", "value", "error"),
    [
        ("spend", Decimal("-10"), ValueError),
        ("spend", Decimal("NaN"), ValueError),
        ("impressions", -1, ValueError),
        ("clicks", -1, ValueError),
        ("leads", -1, ValueError),
        ("clicks", 1.5, TypeError),
        ("leads", True, TypeError),
        ("spend", 100.0, TypeError),
    ],
)
def test_rejects_invalid_campaign_values(
    field: str,
    value: object,
    error: type[Exception],
) -> None:
    record = replace(make_campaign(), **{field: value})

    with pytest.raises(error):
        calculate_campaign_metrics(record)


def test_summary_accepts_generators() -> None:
    campaigns = (
        make_campaign()
        for _ in range(2)
    )

    result = summarize_campaigns(campaigns)

    assert result.campaign_count == 2
    assert result.total_spend == Decimal("200")
