-- URBAN PULSE | Optional reproducibility verification (read-only)
-- Run after loading both service_requests_test and service_requests_replay.
USE urban_pulse_db;

-- 1. Compare record and recorded closure counts across three datasets.
SELECT 'Original Dashboard' AS dataset, COUNT(*) AS total_records,
       COUNT(DISTINCT unique_key) AS distinct_requests,
       SUM(is_closed = 1) AS closed_requests
FROM service_requests
UNION ALL
SELECT 'Test Dataset', COUNT(*), COUNT(DISTINCT unique_key), SUM(is_closed = 1)
FROM service_requests_test
UNION ALL
SELECT 'Original Dataset Replay', COUNT(*), COUNT(DISTINCT unique_key), SUM(is_closed = 1)
FROM service_requests_replay;

-- 2. Compare unique-key membership across the original and replay tables.
-- Expected benchmark: zero keys missing in either direction.
SELECT
    (SELECT COUNT(*) FROM service_requests o
     LEFT JOIN service_requests_replay r ON o.unique_key = r.unique_key
     WHERE r.unique_key IS NULL) AS original_only_keys,
    (SELECT COUNT(*) FROM service_requests_replay r
     LEFT JOIN service_requests o ON r.unique_key = o.unique_key
     WHERE o.unique_key IS NULL) AS replay_only_keys;

-- 3. Compare the other 32 fields for matched unique keys.
-- Text is compared byte-for-byte, NULLs are matched, dates and integers are exact.
-- Floating-point comparisons permit absolute tolerances: 1e-9 degrees for
-- coordinates and 1e-8 hours for resolution duration.
-- Any nonzero difference is a review prompt, not an automatic data change.
SELECT COUNT(*) AS matched_keys,
       COALESCE(SUM(CASE WHEN NOT (
            (CAST(o.`complaint_type` AS BINARY) <=> CAST(r.`complaint_type` AS BINARY))
        AND (CAST(o.`descriptor` AS BINARY) <=> CAST(r.`descriptor` AS BINARY))
        AND (CAST(o.`agency` AS BINARY) <=> CAST(r.`agency` AS BINARY))
        AND (CAST(o.`agency_name` AS BINARY) <=> CAST(r.`agency_name` AS BINARY))
        AND (CAST(o.`location_type` AS BINARY) <=> CAST(r.`location_type` AS BINARY))
        AND (o.`created_date` <=> r.`created_date`)
        AND (o.`closed_date` <=> r.`closed_date`)
        AND (o.`due_date` <=> r.`due_date`)
        AND (o.`resolution_action_updated_date` <=> r.`resolution_action_updated_date`)
        AND (CAST(o.`borough` AS BINARY) <=> CAST(r.`borough` AS BINARY))
        AND (CAST(o.`incident_zip` AS BINARY) <=> CAST(r.`incident_zip` AS BINARY))
        AND (CAST(o.`city` AS BINARY) <=> CAST(r.`city` AS BINARY))
        AND (CAST(o.`incident_address` AS BINARY) <=> CAST(r.`incident_address` AS BINARY))
        AND (CAST(o.`street_name` AS BINARY) <=> CAST(r.`street_name` AS BINARY))
        AND ((o.`latitude` <=> r.`latitude`) OR (o.`latitude` IS NOT NULL AND r.`latitude` IS NOT NULL AND ABS(o.`latitude` - r.`latitude`) <= 0.000000001))
        AND ((o.`longitude` <=> r.`longitude`) OR (o.`longitude` IS NOT NULL AND r.`longitude` IS NOT NULL AND ABS(o.`longitude` - r.`longitude`) <= 0.000000001))
        AND (CAST(o.`community_board` AS BINARY) <=> CAST(r.`community_board` AS BINARY))
        AND (CAST(o.`status` AS BINARY) <=> CAST(r.`status` AS BINARY))
        AND (CAST(o.`original_status` AS BINARY) <=> CAST(r.`original_status` AS BINARY))
        AND (CAST(o.`resolution_description` AS BINARY) <=> CAST(r.`resolution_description` AS BINARY))
        AND (CAST(o.`open_data_channel_type` AS BINARY) <=> CAST(r.`open_data_channel_type` AS BINARY))
        AND (CAST(o.`cross_street_1` AS BINARY) <=> CAST(r.`cross_street_1` AS BINARY))
        AND (CAST(o.`cross_street_2` AS BINARY) <=> CAST(r.`cross_street_2` AS BINARY))
        AND (CAST(o.`park_facility_name` AS BINARY) <=> CAST(r.`park_facility_name` AS BINARY))
        AND (CAST(o.`park_borough` AS BINARY) <=> CAST(r.`park_borough` AS BINARY))
        AND (o.`is_closed` <=> r.`is_closed`)
        AND ((o.`resolution_hours` <=> r.`resolution_hours`) OR (o.`resolution_hours` IS NOT NULL AND r.`resolution_hours` IS NOT NULL AND ABS(o.`resolution_hours` - r.`resolution_hours`) <= 0.00000001))
        AND (o.`created_year` <=> r.`created_year`)
        AND (o.`created_month` <=> r.`created_month`)
        AND (CAST(o.`created_weekday` AS BINARY) <=> CAST(r.`created_weekday` AS BINARY))
        AND (o.`created_hour` <=> r.`created_hour`)
        AND (o.`invalid_date_order` <=> r.`invalid_date_order`)
       ) THEN 1 ELSE 0 END), 0) AS rows_with_field_differences
FROM service_requests o
JOIN service_requests_replay r ON o.unique_key = r.unique_key;
