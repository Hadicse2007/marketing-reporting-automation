
from datetime import date
from decimal import Decimal
from hashlib import sha256

import pytest
from psycopg import Connection

from marketing_reporting.csv_importer import CampaignRecord
from marketing_reporting.reporting import (
    build_campaign_report,
    generate_campaign_report,
)
from marketing_reporting.repositories import (
    CampaignRepository,
    ImportBatchRepository,
)


def create_record(
    campaign: str,
    campaign_date: date,
    spend: str,
    impressions: int,
    clicks: int,
    leads: int,
    source_row_number: int,
) -> CampaignRecord:
    return CampaignRecord(
        date=campaign_date,
        campaign=campaign,
        spend=Decimal(spend),
        impressions=impressions,
        clicks=clicks,
        leads=leads,
        source_row_number=source_row_number,
    )


def test_builds_campaign_wise_and_overall_report() -> None:
    records = (
        create_record(
            "Alpha",
            date(2026, 12, 1),
            "10.00",
            100,
            10,
            1,
            2,
        ),
        create_record(
            "Alpha",
            date(2026, 12, 2),
            "90.00",
            900,
            90,
            90,
            3,
        ),
        create_record(
            "Beta",
            date(2026, 12, 2),
            "50.00",
            1000,
            50,
            10,
            4,
        ),
    )

    report = build_campaign_report(
        records,
        date(2026, 12, 1),
        date(2026, 12, 2),
    )

    assert report.start_date == date(2026, 12, 1)
    assert report.end_date == date(2026, 12, 2)

    assert len(report.campaigns) == 2

    assert tuple(
        item.campaign for item in report.campaigns
    ) == ("Alpha", "Beta")

    overall = report.overall_summary

    assert overall.campaign_count == 3
    assert overall.total_spend == Decimal("150.00")
    assert overall.total_impressions == 2000
    assert overall.total_clicks == 150
    assert overall.total_leads == 101

    assert overall.ctr_percent == Decimal("7.5")
    assert overall.cpc == Decimal("1")
    assert overall.cpl == Decimal("150") / Decimal("101")


def test_campaign_summary_uses_aggregated_totals() -> None:
    records = (
        create_record(
            "Alpha",
            date(2026, 12, 1),
            "10.00",
            100,
            10,
            1,
            2,
        ),
        create_record(
            "Alpha",
            date(2026, 12, 2),
            "90.00",
            900,
            90,
            90,
            3,
        ),
    )

    report = build_campaign_report(
        records,
        date(2026, 12, 1),
        date(2026, 12, 2),
    )

    alpha = report.campaigns[0].summary

    assert alpha.total_spend == Decimal("100.00")
    assert alpha.ctr_percent == Decimal("10")
    assert alpha.cpc == Decimal("1")

    assert alpha.cpl == Decimal("100") / Decimal("91")


def test_empty_records_return_empty_report() -> None:
    report = build_campaign_report(
        (),
        date(2026, 12, 1),
        date(2026, 12, 31),
    )

    assert report.campaigns == ()

    assert report.overall_summary.campaign_count == 0
    assert report.overall_summary.total_spend == Decimal("0")

    assert report.overall_summary.ctr_percent is None
    assert report.overall_summary.cpc is None
    assert report.overall_summary.cpl is None


def test_rejects_invalid_date_range() -> None:
    with pytest.raises(
        ValueError,
        match="start_date cannot be after end_date",
    ):
        build_campaign_report(
            (),
            date(2026, 12, 31),
            date(2026, 12, 1),
        )


def test_rejects_records_outside_date_range() -> None:
    record = create_record(
        "Alpha",
        date(2026, 11, 30),
        "100.00",
        1000,
        100,
        10,
        2,
    )

    with pytest.raises(
        ValueError,
        match="outside the reporting range",
    ):
        build_campaign_report(
            (record,),
            date(2026, 12, 1),
            date(2026, 12, 31),
        )


def test_generates_report_from_database(
    db_connection: Connection,
) -> None:
    file_hash = sha256(
        b"reporting-service-integration-test"
    ).hexdigest()

    batch_id = ImportBatchRepository.create(
        db_connection,
        file_sha256=file_hash,
        source_filename="reporting-test.csv",
        total_rows=2,
        accepted_rows=2,
        rejected_rows=0,
    )

    assert batch_id is not None

    records = (
        create_record(
            "Search Campaign",
            date(2026, 12, 5),
            "100.00",
            5000,
            250,
            25,
            2,
        ),
        create_record(
            "Social Campaign",
            date(2026, 12, 10),
            "200.00",
            10000,
            400,
            40,
            3,
        ),
    )

    CampaignRepository.insert_many(
        db_connection,
        batch_id,
        records,
    )

    report = generate_campaign_report(
        db_connection,
        date(2026, 12, 1),
        date(2026, 12, 31),
    )

    assert report.overall_summary.campaign_count == 2
    assert report.overall_summary.total_spend == Decimal("300.00")

    assert len(report.campaigns) == 2

    assert tuple(
        item.campaign for item in report.campaigns
    ) == ("Search Campaign", "Social Campaign")
