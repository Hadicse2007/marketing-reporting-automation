
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from psycopg import Connection
from psycopg.types.json import Jsonb

from .csv_importer import CampaignRecord, RejectedRow


@dataclass(frozen=True, slots=True)
class ImportBatch:
    id: int
    file_sha256: str
    source_filename: str
    total_rows: int
    accepted_rows: int
    rejected_rows: int


class ImportBatchRepository:
    """Database operations for campaign import batches."""

    @staticmethod
    def create(
        conn: Connection,
        *,
        file_sha256: str,
        source_filename: str,
        total_rows: int,
        accepted_rows: int,
        rejected_rows: int,
    ) -> int | None:
        """Create a batch or return None if its hash already exists."""

        row = conn.execute(
            """
            INSERT INTO campaign_import_batches (
                file_sha256,
                source_filename,
                total_rows,
                accepted_rows,
                rejected_rows
            )
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (file_sha256) DO NOTHING
            RETURNING id
            """,
            (
                file_sha256,
                source_filename,
                total_rows,
                accepted_rows,
                rejected_rows,
            ),
        ).fetchone()

        return row[0] if row is not None else None

    @staticmethod
    def find_by_sha256(
        conn: Connection,
        file_sha256: str,
    ) -> ImportBatch | None:
        """Find an existing import batch by its file hash."""

        row = conn.execute(
            """
            SELECT
                id,
                file_sha256,
                source_filename,
                total_rows,
                accepted_rows,
                rejected_rows
            FROM campaign_import_batches
            WHERE file_sha256 = %s
            """,
            (file_sha256,),
        ).fetchone()

        if row is None:
            return None

        return ImportBatch(*row)


class CampaignRepository:
    """Database operations for accepted campaign records."""

    @staticmethod
    def insert_many(
        conn: Connection,
        import_batch_id: int,
        records: tuple[CampaignRecord, ...],
    ) -> int:
        """Insert validated campaign records for one batch."""

        if not records:
            return 0

        rows = []

        for record in records:
            if record.source_row_number is None:
                raise ValueError(
                    "Campaign record is missing source_row_number."
                )

            if record.source_row_number < 2:
                raise ValueError(
                    "Campaign source row number must be at least 2."
                )

            rows.append(
                (
                    import_batch_id,
                    record.source_row_number,
                    record.date,
                    record.campaign,
                    record.spend,
                    record.impressions,
                    record.clicks,
                    record.leads,
                )
            )

        with conn.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO campaign_records (
                    import_batch_id,
                    source_row_number,
                    campaign_date,
                    campaign_name,
                    spend,
                    impressions,
                    clicks,
                    leads
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                rows,
            )

        return len(rows)

    @staticmethod
    def list_by_batch(
        conn: Connection,
        import_batch_id: int,
    ) -> tuple[CampaignRecord, ...]:
        """Retrieve accepted records in their original CSV order."""

        rows = conn.execute(
            """
            SELECT
                campaign_date,
                campaign_name,
                spend,
                impressions,
                clicks,
                leads,
                source_row_number
            FROM campaign_records
            WHERE import_batch_id = %s
            ORDER BY source_row_number
            """,
            (import_batch_id,),
        ).fetchall()

        return tuple(
            CampaignRecord(
                date=row[0],
                campaign=row[1],
                spend=row[2],
                impressions=row[3],
                clicks=row[4],
                leads=row[5],
                source_row_number=row[6],
            )
            for row in rows
        )

    
    @staticmethod
    def list_by_date_range(
        conn: Connection,
        start_date: date,
        end_date: date,
    ) -> tuple[CampaignRecord, ...]:
        """Retrieve campaign records within an inclusive date range."""

        if start_date > end_date:
            raise ValueError(
                "start_date cannot be after end_date."
            )

        rows = conn.execute(
            """
            SELECT
                campaign_date,
                campaign_name,
                spend,
                impressions,
                clicks,
                leads,
                source_row_number
            FROM campaign_records
            WHERE campaign_date BETWEEN %s AND %s
            ORDER BY
                campaign_date,
                campaign_name,
                import_batch_id,
                source_row_number
            """,
            (start_date, end_date),
        ).fetchall()

        return tuple(
            CampaignRecord(
                date=row[0],
                campaign=row[1],
                spend=row[2],
                impressions=row[3],
                clicks=row[4],
                leads=row[5],
                source_row_number=row[6],
            )
            for row in rows
        )


class RejectionRepository:
    """Database operations for rejected campaign rows."""

    @staticmethod
    def insert_many(
        conn: Connection,
        import_batch_id: int,
        rejected_rows: tuple[RejectedRow, ...],
    ) -> int:
        """Store rejected rows and their validation errors."""

        if not rejected_rows:
            return 0

        rows = [
            (
                import_batch_id,
                rejected.row_number,
                Jsonb(rejected.values),
                list(rejected.errors),
            )
            for rejected in rejected_rows
        ]

        with conn.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO campaign_import_rejections (
                    import_batch_id,
                    source_row_number,
                    raw_values,
                    error_messages
                )
                VALUES (%s, %s, %s, %s)
                """,
                rows,
            )

        return len(rows)

    @staticmethod
    def list_by_batch(
        conn: Connection,
        import_batch_id: int,
    ) -> tuple[RejectedRow, ...]:
        """Retrieve rejected rows and their validation errors."""

        rows = conn.execute(
            """
            SELECT
                source_row_number,
                raw_values,
                error_messages
            FROM campaign_import_rejections
            WHERE import_batch_id = %s
            ORDER BY source_row_number
            """,
            (import_batch_id,),
        ).fetchall()

        return tuple(
            RejectedRow(
                row_number=row[0],
                values=row[1],
                errors=tuple(row[2]),
            )
            for row in rows
        )
