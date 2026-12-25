-- URBAN PULSE | Citizen Complaint Intelligence & Resolution Analytics
-- Source: 04_mysql_storage_sql_analytics.ipynb (original SQL statements preserved)
-- Read-only analytical file. Execute against the validated service_requests table.
-- MySQL 8-compatible CTEs and window functions are used by the original queries.
-- Snapshot: 99,926 unique requests, November 16–25, 2026. Results depend on input data.
-- Tasks 11 and 12 use SQL-extracted values for Python distribution graphics/statistics.
-- Open a MySQL Workbench connection to the project database before execution.
USE urban_pulse_db;

-- ============================================================
-- TASK 01 - TOTAL DISTINCT REQUEST VOLUME
-- ============================================================

-- Distinct and total row counts.
SELECT
    COUNT(DISTINCT unique_key) AS total_distinct_requests,
    COUNT(*) AS total_records
FROM service_requests;

-- ============================================================
-- TASK 02 - TOP 10 COMPLAINT CATEGORIES
-- ============================================================

-- Top ten categories by count.
SELECT
    complaint_type,
    COUNT(*) AS total_requests
FROM service_requests
WHERE complaint_type IS NOT NULL
GROUP BY complaint_type
ORDER BY total_requests DESC
LIMIT 10;

-- ============================================================
-- TASK 03 - AGENCY WORKLOAD DISTRIBUTION
-- ============================================================

-- Requests by agency code and name.
SELECT
    agency,
    agency_name,
    COUNT(*) AS total_requests
FROM service_requests
WHERE agency IS NOT NULL
GROUP BY agency, agency_name
ORDER BY total_requests DESC;

-- ============================================================
-- TASK 04 - BOROUGH-WISE REQUEST DISTRIBUTION
-- ============================================================

-- Named and unspecified boroughs.
SELECT
    borough,
    COUNT(*) AS total_requests
FROM service_requests
WHERE borough IS NOT NULL
  AND TRIM(borough) <> ''
GROUP BY borough
ORDER BY total_requests DESC;

-- ============================================================
-- TASK 05 - MONTHLY REQUEST TREND WITH DAILY DETAIL
-- ============================================================

-- Monthly aggregation; this snapshot contains only one month.
SELECT
    DATE_FORMAT(created_date, '%Y-%m') AS request_month,
    COUNT(*) AS total_requests
FROM service_requests
GROUP BY DATE_FORMAT(created_date, '%Y-%m')
ORDER BY request_month;

-- Daily aggregation; Nov 16 and 25 are partial boundary dates.
SELECT
    DATE(created_date) AS request_date,
    COUNT(*) AS total_requests
FROM service_requests
GROUP BY DATE(created_date)
ORDER BY request_date;

-- ============================================================
-- TASK 06 - WEEKDAY AND HOURLY DEMAND
-- ============================================================

-- Weekday counts; uneven calendar-day coverage limits comparisons.
SELECT
    DAYNAME(created_date) AS weekday,
    WEEKDAY(created_date) AS weekday_number,
    COUNT(*) AS total_requests
FROM service_requests
GROUP BY weekday, weekday_number
ORDER BY weekday_number;

-- Hourly counts based on recorded creation hour.
SELECT
    created_hour,
    COUNT(*) AS total_requests
FROM service_requests
WHERE created_hour IS NOT NULL
GROUP BY created_hour
ORDER BY created_hour;

-- ============================================================
-- TASK 07 - REQUEST STATUS DISTRIBUTION
-- ============================================================

-- Standardized status, not untouched original_status.
SELECT
    status,
    COUNT(*) AS total_requests
FROM service_requests
GROUP BY status
ORDER BY total_requests DESC;

-- ============================================================
-- TASK 08 - DESCRIPTIVE STATISTICS FOR RESOLUTION DURATION
-- ============================================================

-- Population standard deviation and variance; median and quartiles appear in tasks 11–12.
SELECT
    COUNT(resolution_hours) AS valid_records,
    COUNT(*) - COUNT(resolution_hours) AS missing_records,
    ROUND(AVG(resolution_hours), 2) AS mean_hours,
    ROUND(MIN(resolution_hours), 2) AS minimum_hours,
    ROUND(MAX(resolution_hours), 2) AS maximum_hours,
    ROUND(MAX(resolution_hours) - MIN(resolution_hours), 2) AS range_hours,
    ROUND(STDDEV_POP(resolution_hours), 2) AS standard_deviation,
    ROUND(VARIANCE(resolution_hours), 2) AS variance
FROM service_requests;

-- ============================================================
-- TASK 09 - MEDIAN RESOLUTION DURATION BY COMPLAINT CATEGORY
-- ============================================================

-- Window-function median; minimum 10 valid durations; top 15.
WITH ranked_requests AS (
    SELECT
        complaint_type,
        resolution_hours,
        ROW_NUMBER() OVER (
            PARTITION BY complaint_type
            ORDER BY resolution_hours
        ) AS row_num,
        COUNT(*) OVER (
            PARTITION BY complaint_type
        ) AS category_count
    FROM service_requests
    WHERE complaint_type IS NOT NULL
      AND resolution_hours IS NOT NULL
),
category_medians AS (
    SELECT
        complaint_type,
        COUNT(*) AS valid_resolution_records,
        AVG(
            CASE
                WHEN row_num IN (
                    FLOOR((category_count + 1) / 2),
                    FLOOR((category_count + 2) / 2)
                )
                THEN resolution_hours
            END
        ) AS median_resolution_hours,
        AVG(resolution_hours) AS mean_resolution_hours
    FROM ranked_requests
    GROUP BY complaint_type
)
SELECT
    complaint_type,
    valid_resolution_records,
    ROUND(mean_resolution_hours, 2) AS mean_resolution_hours,
    ROUND(median_resolution_hours, 2) AS median_resolution_hours
FROM category_medians
WHERE valid_resolution_records >= 10
ORDER BY median_resolution_hours DESC
LIMIT 15;

-- ============================================================
-- TASK 10 - MEDIAN RESOLUTION DURATION BY AGENCY
-- ============================================================

-- Window-function median; minimum 10 valid durations.
WITH ranked_requests AS (
    SELECT
        agency,
        agency_name,
        resolution_hours,
        ROW_NUMBER() OVER (
            PARTITION BY agency
            ORDER BY resolution_hours
        ) AS row_num,
        COUNT(*) OVER (
            PARTITION BY agency
        ) AS agency_count
    FROM service_requests
    WHERE agency IS NOT NULL
      AND resolution_hours IS NOT NULL
),
agency_medians AS (
    SELECT
        agency,
        agency_name,
        COUNT(*) AS valid_resolution_records,
        AVG(
            CASE
                WHEN row_num IN (
                    FLOOR((agency_count + 1) / 2),
                    FLOOR((agency_count + 2) / 2)
                )
                THEN resolution_hours
            END
        ) AS median_resolution_hours,
        AVG(resolution_hours) AS mean_resolution_hours
    FROM ranked_requests
    GROUP BY agency, agency_name
)
SELECT
    agency,
    agency_name,
    valid_resolution_records,
    ROUND(mean_resolution_hours, 2) AS mean_resolution_hours,
    ROUND(median_resolution_hours, 2) AS median_resolution_hours
FROM agency_medians
WHERE valid_resolution_records >= 10
ORDER BY median_resolution_hours DESC;

-- ============================================================
-- TASK 11 - IQR-BASED RESOLUTION TIME OUTLIER INVESTIGATION
-- ============================================================

-- Interpolated quartiles, fences, outlier counts and percentage.
WITH ordered_values AS (
    SELECT
        resolution_hours,
        ROW_NUMBER() OVER (
            ORDER BY resolution_hours
        ) AS row_num,
        COUNT(*) OVER () AS total_count
    FROM service_requests
    WHERE resolution_hours IS NOT NULL
),
quartile_positions AS (
    SELECT
        MAX(total_count) AS total_count,
        FLOOR(1 + (MAX(total_count) - 1) * 0.25) AS q1_lower_position,
        CEIL(1 + (MAX(total_count) - 1) * 0.25) AS q1_upper_position,
        FLOOR(1 + (MAX(total_count) - 1) * 0.75) AS q3_lower_position,
        CEIL(1 + (MAX(total_count) - 1) * 0.75) AS q3_upper_position
    FROM ordered_values
),
quartile_components AS (
    SELECT
        qp.total_count,
        qp.q1_lower_position,
        qp.q1_upper_position,
        qp.q3_lower_position,
        qp.q3_upper_position,
        MAX(CASE WHEN ov.row_num = qp.q1_lower_position
            THEN ov.resolution_hours END) AS q1_lower,
        MAX(CASE WHEN ov.row_num = qp.q1_upper_position
            THEN ov.resolution_hours END) AS q1_upper,
        MAX(CASE WHEN ov.row_num = qp.q3_lower_position
            THEN ov.resolution_hours END) AS q3_lower,
        MAX(CASE WHEN ov.row_num = qp.q3_upper_position
            THEN ov.resolution_hours END) AS q3_upper
    FROM ordered_values ov
    CROSS JOIN quartile_positions qp
    GROUP BY
        qp.total_count,
        qp.q1_lower_position,
        qp.q1_upper_position,
        qp.q3_lower_position,
        qp.q3_upper_position
),
quartiles AS (
    SELECT
        q1_lower + (
            1 + (total_count - 1) * 0.25 - q1_lower_position
        ) * (q1_upper - q1_lower) AS q1,
        q3_lower + (
            1 + (total_count - 1) * 0.75 - q3_lower_position
        ) * (q3_upper - q3_lower) AS q3
    FROM quartile_components
),
fences AS (
    SELECT
        q1,
        q3,
        q3 - q1 AS iqr,
        q1 - 1.5 * (q3 - q1) AS lower_fence,
        q3 + 1.5 * (q3 - q1) AS upper_fence
    FROM quartiles
)
SELECT
    COUNT(*) AS valid_resolution_records,
    ROUND(MAX(f.q1), 4) AS q1_hours,
    ROUND(MAX(f.q3), 4) AS q3_hours,
    ROUND(MAX(f.iqr), 4) AS iqr_hours,
    ROUND(MAX(f.lower_fence), 4) AS lower_fence_hours,
    ROUND(MAX(f.upper_fence), 4) AS upper_fence_hours,
    SUM(
        CASE
            WHEN sr.resolution_hours < f.lower_fence THEN 1
            ELSE 0
        END
    ) AS lower_outlier_records,
    SUM(
        CASE
            WHEN sr.resolution_hours > f.upper_fence THEN 1
            ELSE 0
        END
    ) AS upper_outlier_records,
    SUM(
        CASE
            WHEN sr.resolution_hours < f.lower_fence
              OR sr.resolution_hours > f.upper_fence
            THEN 1
            ELSE 0
        END
    ) AS total_outlier_records,
    ROUND(
        100.0 * SUM(
            CASE
                WHEN sr.resolution_hours < f.lower_fence
                  OR sr.resolution_hours > f.upper_fence
                THEN 1
                ELSE 0
            END
        ) / COUNT(*),
        2
    ) AS outlier_percentage
FROM service_requests sr
CROSS JOIN fences f
WHERE sr.resolution_hours IS NOT NULL;

-- Supporting duration data for Python histogram.
SELECT resolution_hours
FROM service_requests
WHERE resolution_hours IS NOT NULL;

-- ============================================================
-- TASK 12 - RESOLUTION-TIME SKEWNESS AND DISTRIBUTION ANALYSIS
-- ============================================================

-- Retrieve valid durations for pandas mean, median, sample std, skewness and excess kurtosis.
SELECT resolution_hours
FROM service_requests
WHERE resolution_hours IS NOT NULL;

-- Notebook 04 calculates mean(), median(), std(), skew() and kurt()
-- on the extracted pandas resolution_hours series; these are not separate SQL queries.
-- Notebook 03 and Task 12 contain the full statistical and visualization evidence.

-- ============================================================
-- TASK 13 - GEOGRAPHIC COMPLAINT CONCENTRATION
-- ============================================================

-- Borough coordinate coverage.
SELECT
    borough,
    COUNT(*) AS total_requests,
    COUNT(latitude) AS records_with_latitude,
    COUNT(longitude) AS records_with_longitude,
    COUNT(
        CASE
            WHEN latitude IS NOT NULL
             AND longitude IS NOT NULL
            THEN 1
        END
    ) AS records_with_coordinates
FROM service_requests
GROUP BY borough
ORDER BY total_requests DESC;

-- Coordinate data for scatter plot; exclude unspecified boroughs.
SELECT
    borough,
    latitude,
    longitude
FROM service_requests
WHERE latitude IS NOT NULL
  AND longitude IS NOT NULL
  AND borough IS NOT NULL
  AND borough <> 'Unspecified';

-- ============================================================
-- TASK 14 - RECORDED CLOSURE-RATE COMPARISON
-- ============================================================

-- Recorded closure counts and percentages by borough.
SELECT
    COALESCE(NULLIF(borough, ''), 'Unspecified') AS borough,
    COUNT(*) AS total_requests,
    SUM(CASE WHEN is_closed = 1 THEN 1 ELSE 0 END) AS closed_requests,
    SUM(CASE WHEN is_closed = 0 THEN 1 ELSE 0 END) AS not_closed_requests,
    ROUND(
        100.0 * SUM(CASE WHEN is_closed = 1 THEN 1 ELSE 0 END)
        / COUNT(*),
        2
    ) AS closure_rate_percentage
FROM service_requests
GROUP BY COALESCE(NULLIF(borough, ''), 'Unspecified')
ORDER BY closure_rate_percentage DESC;

-- Supporting status and closure flag consistency check.
SELECT
    COALESCE(NULLIF(status, ''), 'Unspecified') AS request_status,
    is_closed,
    COUNT(*) AS total_requests
FROM service_requests
GROUP BY
    COALESCE(NULLIF(status, ''), 'Unspecified'),
    is_closed
ORDER BY
    request_status,
    is_closed;

-- ============================================================
-- TASK 15 - HIGH-VOLUME COMPLAINT CATEGORIES WITH LONG RESOLUTION TIMES
-- ============================================================

-- Minimum 100 requests and 10 valid durations; top 20 by median.
WITH category_metrics AS (
    SELECT
        complaint_type,
        COUNT(*) AS total_requests,
        COUNT(resolution_hours) AS valid_resolution_records,
        AVG(resolution_hours) AS mean_resolution_hours
    FROM service_requests
    WHERE complaint_type IS NOT NULL
      AND TRIM(complaint_type) <> ''
    GROUP BY complaint_type
),
ranked_durations AS (
    SELECT
        complaint_type,
        resolution_hours,
        ROW_NUMBER() OVER (
            PARTITION BY complaint_type
            ORDER BY resolution_hours
        ) AS row_num,
        COUNT(*) OVER (
            PARTITION BY complaint_type
        ) AS group_count
    FROM service_requests
    WHERE resolution_hours IS NOT NULL
      AND complaint_type IS NOT NULL
      AND TRIM(complaint_type) <> ''
),
category_medians AS (
    SELECT
        complaint_type,
        AVG(resolution_hours) AS median_resolution_hours
    FROM ranked_durations
    WHERE row_num IN (
        FLOOR((group_count + 1) / 2),
        FLOOR((group_count + 2) / 2)
    )
    GROUP BY complaint_type
)
SELECT
    cm.complaint_type,
    cm.total_requests,
    cm.valid_resolution_records,
    ROUND(cm.mean_resolution_hours, 2) AS mean_resolution_hours,
    ROUND(md.median_resolution_hours, 2) AS median_resolution_hours
FROM category_metrics cm
JOIN category_medians md
    ON cm.complaint_type = md.complaint_type
WHERE cm.total_requests >= 100
  AND cm.valid_resolution_records >= 10
ORDER BY
    md.median_resolution_hours DESC,
    cm.total_requests DESC
LIMIT 20;
