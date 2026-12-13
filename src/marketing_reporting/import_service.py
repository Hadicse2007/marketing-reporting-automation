
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from psycopg import Connection

from .csv_importer import read_campaign_csv
from .database import get_connection
from .repositories import (
    CampaignRepository,
    ImportBatch,
    ImportBatchRepository,
    RejectionRepository,
)


@dataclass(frozen=True, slots=True)
class CampaignImportOutcome:
    batch_id: int
    file_sha256: str
    source_filename: str
    total_rows: int
    accepted_rows: int
    rejected_rows: int
    is_duplicate: bool


class CampaignImportService:
    """Coordinate CSV validation and atomic database persistence."""

    def __init__(
        self,
        connection_factory: Callable[[], Connection] | None = None,
    ) -> None:
        self._connection_factory = (
            connection_factory or get_connection
        )

    @staticmethod
    def _calculate_sha256(file_path: Path) -> str:
        """Calculate SHA-256 hash without loading the entire file."""

        file_hash = hashlib.sha256()

        with file_path.open("rb") as source:
            for chunk in iter(
                lambda: source.read(1024 * 1024),
                b"",
            ):
                file_hash.update(chunk)

        return file_hash.hexdigest()

    @staticmethod
    def _build_duplicate_outcome(
        batch: ImportBatch,
    ) -> CampaignImportOutcome:
        """Build a result for an already imported file."""

        return CampaignImportOutcome(
            batch_id=batch.id,
            file_sha256=batch.file_sha256,
            source_filename=batch.source_filename,
            total_rows=batch.total_rows,
            accepted_rows=batch.accepted_rows,
            rejected_rows=batch.rejected_rows,
            is_duplicate=True,
        )

    def import_file(
        self,
        file_path: str | Path,
    ) -> CampaignImportOutcome:
        """Validate and persist a campaign CSV atomically."""

        source = Path(file_path)

        # 1. Validate the CSV before opening a database transaction.
        import_result = read_campaign_csv(source)

        accepted_count = import_result.accepted_count
        rejected_count = import_result.rejected_count
        total_count = import_result.total_rows

        # 2. Verify row-count reconciliation.
        if total_count != accepted_count + rejected_count:
            raise ValueError(
                "Import row counts do not reconcile: "
                f"total={total_count}, "
                f"accepted={accepted_count}, "
                f"rejected={rejected_count}."
            )

        # 3. Calculate the file fingerprint.
        file_hash = self._calculate_sha256(source)

        # 4. Use one connection and one transaction for all writes.
        with self._connection_factory() as conn:

            # Create the import batch.
            batch_id = ImportBatchRepository.create(
                conn,
                file_sha256=file_hash,
                source_filename=source.name,
                total_rows=total_count,
                accepted_rows=accepted_count,
                rejected_rows=rejected_count,
            )

            # 5. Stop if the same file was imported previously.
            if batch_id is None:
                existing_batch = (
                    ImportBatchRepository.find_by_sha256(
                        conn,
                        file_hash,
                    )
                )

                if existing_batch is None:
                    raise RuntimeError(
                        "Duplicate batch detected, but the "
                        "existing import batch could not be found."
                    )

                return self._build_duplicate_outcome(
                    existing_batch
                )

            # 6. Persist accepted campaign records.
            inserted_campaigns = CampaignRepository.insert_many(
                conn,
                batch_id,
                import_result.valid_records,
            )

            # 7. Persist rejected rows and validation errors.
            inserted_rejections = RejectionRepository.insert_many(
                conn,
                batch_id,
                import_result.rejected_rows,
            )

            # 8. Verify actual inserted counts.
            if inserted_campaigns != accepted_count:
                raise RuntimeError(
                    "Accepted campaign count mismatch: "
                    f"expected={accepted_count}, "
                    f"inserted={inserted_campaigns}."
                )

            if inserted_rejections != rejected_count:
                raise RuntimeError(
                    "Rejected row count mismatch: "
                    f"expected={rejected_count}, "
                    f"inserted={inserted_rejections}."
                )

            # Leaving the connection context commits the transaction.
            return CampaignImportOutcome(
                batch_id=batch_id,
                file_sha256=file_hash,
                source_filename=source.name,
                total_rows=total_count,
                accepted_rows=inserted_campaigns,
                rejected_rows=inserted_rejections,
                is_duplicate=False,
            )
