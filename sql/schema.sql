
-- Marketing Reporting Automation
-- PostgreSQL database schema

-- 1. Import batch metadata
CREATE TABLE IF NOT EXISTS campaign_import_batches (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    file_sha256 VARCHAR(64) NOT NULL UNIQUE
        CHECK (file_sha256 ~ '^[0-9a-f]{64}$'),

    source_filename TEXT NOT NULL
        CHECK (BTRIM(source_filename) <> ''),

    imported_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    total_rows INTEGER NOT NULL DEFAULT 0
        CHECK (total_rows >= 0),

    accepted_rows INTEGER NOT NULL DEFAULT 0
        CHECK (accepted_rows >= 0),

    rejected_rows INTEGER NOT NULL DEFAULT 0
        CHECK (rejected_rows >= 0),

    CONSTRAINT chk_import_row_reconciliation
        CHECK (total_rows = accepted_rows + rejected_rows)
);


-- 2. Accepted campaign records
CREATE TABLE IF NOT EXISTS campaign_records (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    import_batch_id BIGINT NOT NULL
        REFERENCES campaign_import_batches(id)
        ON DELETE CASCADE,

    source_row_number INTEGER NOT NULL
        CHECK (source_row_number >= 2),

    campaign_date DATE NOT NULL,

    campaign_name TEXT NOT NULL
        CHECK (BTRIM(campaign_name) <> ''),

    spend NUMERIC NOT NULL
    CHECK (
        spend >= 0
        AND spend NOT IN (
            'NaN'::NUMERIC,
            'Infinity'::NUMERIC,
            '-Infinity'::NUMERIC
        )
    ),

    impressions BIGINT NOT NULL
        CHECK (impressions >= 0),

    clicks BIGINT NOT NULL
        CHECK (clicks >= 0),

    leads BIGINT NOT NULL
        CHECK (leads >= 0),

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_campaign_batch_row
        UNIQUE (import_batch_id, source_row_number)
);


-- 3. Rejected campaign records
CREATE TABLE IF NOT EXISTS campaign_import_rejections (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    import_batch_id BIGINT NOT NULL
        REFERENCES campaign_import_batches(id)
        ON DELETE CASCADE,

    source_row_number INTEGER NOT NULL
        CHECK (source_row_number >= 2),

    raw_values JSONB NOT NULL,

    error_messages TEXT[] NOT NULL
        CHECK (CARDINALITY(error_messages) > 0),

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_rejection_batch_row
        UNIQUE (import_batch_id, source_row_number)
);


-- 4. Indexes for reporting queries

CREATE INDEX IF NOT EXISTS idx_campaign_records_date
    ON campaign_records(campaign_date);

CREATE INDEX IF NOT EXISTS idx_campaign_records_name_date
    ON campaign_records(campaign_name, campaign_date);


-- 5. Table documentation
COMMENT ON TABLE campaign_import_batches IS
    'Metadata and reconciliation counts for imported CSV files.';

COMMENT ON TABLE campaign_records IS
    'Validated campaign records, one row per accepted source CSV row.';

COMMENT ON TABLE campaign_import_rejections IS
    'Rejected CSV rows with their original values and validation errors.';
