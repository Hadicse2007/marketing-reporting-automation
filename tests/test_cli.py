
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import pytest

from marketing_reporting import cli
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
