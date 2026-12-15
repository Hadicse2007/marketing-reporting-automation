
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from marketing_reporting import cli
from marketing_reporting.csv_importer import RejectedRow
from marketing_reporting.reporting import build_campaign_report


@contextmanager
def fake_connection():
    yield object()


def create_empty_report():
    return build_campaign_report(
        (),
        date(2026, 12, 1),
        date(2026, 12, 31),
    )


def test_generates_csv_with_default_output(
    monkeypatch,
    tmp_path,
    capsys,
) -> None:
    monkeypatch.chdir(tmp_path)

    report = create_empty_report()
    exported = {}

    monkeypatch.setattr(
        cli,
        "get_connection",
        fake_connection,
    )

    monkeypatch.setattr(
        cli,
        "generate_campaign_report",
        lambda conn, start, end: report,
    )

    def fake_export(actual_report, output_path):
        exported["report"] = actual_report
        exported["path"] = Path(output_path)
        return Path(output_path)

    monkeypatch.setattr(
        cli,
        "export_report_csv",
        fake_export,
    )

    result = cli.main(
        [
            "report",
            "--start-date", "2026-12-01",
            "--end-date", "2026-12-31",
            "--format", "csv",
        ]
    )

    assert result == 0
    assert exported["report"] is report

    assert exported["path"] == Path(
        "reports/campaign_report_2026-12-01_2026-12-31.csv"
    )

    assert "Marketing Campaign Report Generated" in (
        capsys.readouterr().out
    )


def test_generates_excel_with_custom_output(
    monkeypatch,
    tmp_path,
) -> None:
    report = create_empty_report()
    output_path = tmp_path / "custom_report.xlsx"

    exported = {}

    monkeypatch.setattr(
        cli,
        "get_connection",
        fake_connection,
    )

    monkeypatch.setattr(
        cli,
        "generate_campaign_report",
        lambda conn, start, end: report,
    )

    def fake_export(actual_report, path):
        exported["path"] = Path(path)
        return Path(path)

    monkeypatch.setattr(
        cli,
        "export_report_excel",
        fake_export,
    )

    result = cli.main(
        [
            "report",
            "--start-date", "2026-12-01",
            "--end-date", "2026-12-31",
            "--format", "excel",
            "--output", str(output_path),
        ]
    )

    assert result == 0
    assert exported["path"] == output_path



def test_rejects_invalid_date_range(
    monkeypatch,
    capsys,
) -> None:
    monkeypatch.setattr(
        cli,
        "get_connection",
        lambda: pytest.fail(
            "Database should not be accessed."
        ),
    )

    result = cli.main(
        [
            "report",
            "--start-date", "2026-12-31",
            "--end-date", "2026-12-01",
        ]
    )

    captured = capsys.readouterr()

    assert result == 1
    assert (
        "Error: start_date cannot be after end_date."
        in captured.err
    )



def test_rejects_invalid_date_format() -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(
            [
                "report",
                "--start-date", "01-12-2026",
                "--end-date", "2026-12-31",
            ]
        )

    assert exc.value.code == 2


def test_import_command_reports_rejected_rows(
    monkeypatch,
    capsys,
) -> None:
    outcome = SimpleNamespace(
        batch_id=12,
        source_filename="campaigns.csv",
        total_rows=3,
        accepted_rows=2,
        rejected_rows=1,
        is_duplicate=False,
    )
    rejected = (
        RejectedRow(
            row_number=4,
            values={
                "date": "bad-date",
                "campaign": "Broken Campaign",
                "spend": "10",
                "impressions": "100",
                "clicks": "10",
                "leads": "1",
            },
            errors=("date must use YYYY-MM-DD format.",),
        ),
    )

    class FakeImportService:
        def import_file(self, path):
            assert path == Path("campaigns.csv")
            return outcome

    monkeypatch.setattr(
        cli,
        "CampaignImportService",
        FakeImportService,
    )
    monkeypatch.setattr(
        cli,
        "get_connection",
        fake_connection,
    )
    monkeypatch.setattr(
        cli.RejectionRepository,
        "list_by_batch",
        staticmethod(
            lambda conn, batch_id: rejected
            if batch_id == 12
            else pytest.fail("Unexpected batch ID.")
        ),
    )

    result = cli.main(
        [
            "import",
            "campaigns.csv",
            "--show-rejections",
        ]
    )

    captured = capsys.readouterr()

    assert result == 0
    assert captured.out.startswith("\nCampaign CSV Import Completed\n")
    assert "\nRejected row details:\n" in captured.out
    assert "Status: Imported" in captured.out
    assert "Rows processed: 3" in captured.out
    assert "Accepted rows: 2" in captured.out
    assert "Rejected rows: 1" in captured.out
    assert (
        "Row 4: date must use YYYY-MM-DD format."
        in captured.out
    )


def test_duplicate_import_command_reports_reuse(
    monkeypatch,
    capsys,
) -> None:
    outcome = SimpleNamespace(
        batch_id=7,
        source_filename="campaigns.csv",
        total_rows=6,
        accepted_rows=6,
        rejected_rows=0,
        is_duplicate=True,
    )

    class FakeImportService:
        def import_file(self, path):
            return outcome

    monkeypatch.setattr(
        cli,
        "CampaignImportService",
        FakeImportService,
    )

    result = cli.main(["import", "campaigns.csv"])

    captured = capsys.readouterr()

    assert result == 0
    assert "Duplicate skipped; existing batch reused" in captured.out
    assert "Batch ID: 7" in captured.out
    assert "Rejected rows: 0" in captured.out
