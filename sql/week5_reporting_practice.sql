-- Week 5 SQL practice
-- Run after applying sql/schema.sql and importing data/week5_sample_campaigns.csv.
-- Replace the date literals when practising with another reporting period.

-- 1) JOIN: connect each accepted campaign row to its import batch.
-- campaign_records.import_batch_id is a foreign key to
-- campaign_import_batches.id.
SELECT
    cr.campaign_date,
    cr.campaign_name,
    cr.spend,
    cr.impressions,
    cr.clicks,
    cr.leads,
    b.id AS import_batch_id,
    b.source_filename,
    b.imported_at
FROM campaign_records AS cr
INNER JOIN campaign_import_batches AS b
    ON b.id = cr.import_batch_id
WHERE cr.campaign_date BETWEEN DATE '2026-11-01' AND DATE '2026-11-30'
ORDER BY cr.campaign_date, cr.campaign_name;


-- 2) GROUP BY: calculate one aggregate row per campaign.
-- NULLIF prevents division-by-zero errors; a zero denominator yields NULL.
SELECT
    campaign_name,
    COUNT(*) AS record_count,
    SUM(spend) AS total_spend,
    SUM(impressions) AS total_impressions,
    SUM(clicks) AS total_clicks,
    SUM(leads) AS total_leads,
    ROUND(
        100.0 * SUM(clicks) / NULLIF(SUM(impressions), 0),
        2
    ) AS ctr_percent,
    ROUND(
        SUM(spend) / NULLIF(SUM(clicks), 0),
        2
    ) AS cpc,
    ROUND(
        SUM(spend) / NULLIF(SUM(leads), 0),
        2
    ) AS cpl
FROM campaign_records
WHERE campaign_date BETWEEN DATE '2026-11-01' AND DATE '2026-11-30'
GROUP BY campaign_name
ORDER BY total_spend DESC, campaign_name;


-- 3) JOIN + GROUP BY: summarize campaign rows by their source import batch.
SELECT
    b.source_filename,
    COUNT(cr.id) AS accepted_rows,
    SUM(cr.spend) AS total_spend,
    SUM(cr.impressions) AS total_impressions,
    SUM(cr.clicks) AS total_clicks,
    SUM(cr.leads) AS total_leads
FROM campaign_import_batches AS b
INNER JOIN campaign_records AS cr
    ON cr.import_batch_id = b.id
GROUP BY b.id, b.source_filename
ORDER BY b.id;
