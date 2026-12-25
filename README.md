# URBAN PULSE

**Citizen Complaint Intelligence & Resolution Analytics**

An end-to-end civic analytics project using the NYC 311 Service Requests public dataset. The project acquires records through the NYC Open Data API, prepares and validates data using Python, stores it in MySQL, answers 15 analyst investigations through SQL and Python, and presents an interactive six-page Streamlit dashboard.

## 1. Objectives

- Extract approximately 100,000 NYC 311 records with recorded extraction metadata.
- Produce a documented, analysis-ready dataset with valid request identifiers, closure indicators, resolution durations and temporal fields.
- Analyze complaint demand, agency workload, temporal variation, recorded closure and geographical concentration.
- Validate the MySQL loading process with staging tables and demonstrate reproducibility.
- Communicate findings and limitations through interactive dashboards and supporting documentation.

## 2. Data source and scope

- **Source:** NYC Open Data, 311 Service Requests from 2020 to Present
- **Dataset ID:** `erm2-nwe9`
- **Dataset page:** https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2020-to-Present/erm2-nwe9
- **API endpoint:** https://data.cityofnewyork.us/resource/erm2-nwe9.json
- **Original extraction:** 100,000 records, 44 source fields
- **Observed raw creation-date range:** November 16–25, 2026 (partial first and last days)
- **Final analytical dataset:** 99,926 unique records and 33 fields

This is a bounded snapshot, not a complete monthly or annual NYC 311 dataset. Results depend on the extraction date, pagination, selected records and source updates. A separate 1,000-record extraction was used to test the reusable pipeline; it is not the original dashboard dataset.

## 3. Architecture

```mermaid
flowchart TD
    A[NYC Open Data API] --> B[api_extraction.py]
    B --> C[Raw CSV and extraction metadata]
    C --> D[data_cleaning.py]
    D --> E[Cleaned CSV and quality reports]
    E --> F[mysql_loader.py]
    F --> G[MySQL staging table]
    G --> H{Validation passes?}
    H -->|Yes| I[Validated service_requests table]
    H -->|No| J[Stop publication]
    I --> K[SQL and Python analytics]
    I --> L[Streamlit dashboard]
    K --> M[15 investigations and findings]
    L --> N[Six interactive analytical pages]
```

The standalone extraction module retries transient HTTP failures and writes each new extract into a distinct snapshot folder. Cleaning produces the final 33-field schema and separate rejection/duplicate records. The loader validates the cleaned CSV, inserts batches into staging, checks staging counts and consistency, publishes within a transaction, and verifies the final table. Existing targets require explicit replacement authorization; the dashboard's live table requires explicit publication authorization.

## 4. Project structure

```text
urban_pulse/
├── .streamlit/
│   └── config.toml
├── data/
│   ├── raw/
│   │   ├── nyc311_raw_100k.csv
│   │   ├── nyc311_100k_metadata.json
│   │   └── refresh/
│   └── processed/
│       ├── nyc311_analytical_100k.csv
│       ├── nyc311_cleaned_100k.csv
│       ├── nyc311_rejected_records.csv
│       ├── nyc311_data_dictionary.csv
│       ├── nyc311_data_dictionary_final.csv
│       ├── refresh/
│       └── replay_original/
├── notebooks/
│   ├── 01_api_inspection.ipynb
│   ├── 02_data_cleaning.ipynb
│   ├── 03_statistical_analysis.ipynb
│   └── 04_mysql_storage_sql_analytics.ipynb
├── src/
│   ├── __init__.py
│   ├── api_extraction.py
│   ├── data_cleaning.py
│   ├── mysql_loader.py
│   ├── db_connection.py
│   ├── ui_theme.py
│   ├── complaint_analytics.py
│   ├── agency_analytics.py
│   ├── temporal_analytics.py
│   ├── resolution_analytics.py
│   └── geographic_analytics.py
├── sql/
│   ├── schema.sql
│   ├── analyst_queries.sql
│   └── pipeline_validation.sql
├── reports/
│   └── data_quality_report.csv
├── logs/
├── app.py
├── requirements.txt
├── .env.example
├── .env                  # Local only; never commit credentials
├── .gitignore
└── README.md
```

Generated snapshots and logs are local artifacts. Some folders/files may be excluded from a public repository; a new extract or an authorized copy of the original raw CSV is required to reproduce the data.

## 5. Technology stack

| Layer | Technology |
|---|---|
| Acquisition | requests, urllib3, Socrata API |
| Preparation and statistics | pandas, NumPy |
| Database | MySQL 8, SQLAlchemy, PyMySQL |
| EDA and visualizations | Jupyter notebooks, Matplotlib, Plotly |
| Application | Streamlit |
| Configuration | python-dotenv, environment variables |
| Development | Python, VS Code, MySQL Workbench |

Use the Python version and pinned dependency versions recorded in the development environment. Install MySQL separately.

## 6. Installation and configuration

### Windows (Command Prompt)

From the project root, for a new checkout:

```cmd
python --version
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python -m pip check
```

Activate the existing virtual environment instead of recreating it if already installed.

Create an empty MySQL database if setting up a new instance:

```sql
CREATE DATABASE IF NOT EXISTS urban_pulse_db
    CHARACTER SET utf8mb4;
```

Make sure your MySQL account has the required permissions for the target database (read, create, insert, delete and, for temporary staging cleanup, drop). Configure a local `.env` using `.env.example`:

```dotenv
DB_HOST=localhost
DB_PORT=3306
DB_USER=your_mysql_user
DB_PASSWORD=your_mysql_password
DB_NAME=urban_pulse_db
```

Never commit real credentials or overwrite an existing working `.env` with a placeholder. The MySQL loader reads the checked-in schema and creates its tables when needed.

## 7. Running the project

### Option A — Run the validated dashboard

If the original 99,926-record `service_requests` table already exists and has been validated, do not reload it.

```cmd
streamlit run app.py
```

Open http://localhost:8501. The global date, borough and complaint-type filters apply across all six pages. The overview includes five KPIs and a downloadable filtered record preview. Internet access may be needed for geographic map tiles; the coordinate scatter plot is an offline alternative.

### Option B — Test a new data extract without disturbing the live dashboard

Extract 1,000 records in two batches, with an exclusive upper creation-date boundary:

```cmd
python -m src.api_extraction --limit 1000 --batch-size 500 --end-date 2026-11-25
```

This writes a new timestamped folder under `data/raw/refresh/`. Replace `RUN_ID` in the examples below with the actual folder name printed by the extraction script.

```cmd
python -m src.data_cleaning --input "data\raw\refresh\RUN_ID\nyc311_raw.csv" --output-dir "data\processed\refresh\RUN_ID"
python -m src.mysql_loader --input "data\processed\refresh\RUN_ID\nyc311_cleaned.csv" --validate-only
python -m src.mysql_loader --input "data\processed\refresh\RUN_ID\nyc311_cleaned.csv" --target service_requests_test
```

The cleaning destination must be a **new** folder. If the MySQL test table already exists, the loader refuses replacement unless explicitly authorized. Use `--replace-existing` only for a table whose existing contents can be discarded safely. This test does not populate or replace the live dashboard table.

### Option C — Reproduce the original project snapshot

Use the original saved 100,000-row raw CSV, not a newly downloaded extract. Pick a new output directory if one already exists.

```cmd
python -m src.data_cleaning --input "data\raw\nyc311_raw_100k.csv" --output-dir "data\processed\replay_original"
python -m src.mysql_loader --input "data\processed\replay_original\nyc311_cleaned.csv" --target service_requests_replay
```

If `replay_original` already exists, reuse its validated cleaned CSV or choose another new directory. Replaying the original snapshot produced 99,926 cleaned rows, 73 invalid-date rejections and one removed duplicate.

### Option D — First-time dashboard setup on an empty database

After validating the cleaned CSV, the following command is for an **intentionally empty** project database where the live table does not already exist. It explicitly allows publication to the dashboard table:

```cmd
python -m src.mysql_loader --input "data\processed\replay_original\nyc311_cleaned.csv" --target service_requests --publish-live
streamlit run app.py
```

For an existing project database, use Option A. Do not run a live replacement during project demonstration. A fresh API extract will produce a different sample and its dashboard figures will differ from this README.

## 8. Notebook workflow

| Notebook | Purpose |
|---|---|
| 01 | API extraction, inspection, source field selection, feature engineering and initial data dictionary |
| 02 | Date validation, status standardization, deduplication, cleaning, final dictionary and data-quality report |
| 03 | Central tendency, spread, quartiles, IQR, distributions, skewness and excess kurtosis |
| 04 | MySQL schema, staging and final validation; 15 SQL/Python investigations with written interpretations |

The notebooks retain the original execution outputs for evidence. Some original notebook paths refer to the development machine's project directory; the standalone scripts use portable input/output paths. For independent execution, use the standalone pipeline or update the notebook project path as necessary before running.

The file `sql/analyst_queries.sql` preserves 20 original SQL statements across the 15 investigations. Task 12 uses SQL to retrieve valid durations and Python for skewness and excess kurtosis, so refer to the statistical notebook for the accompanying calculation.

## 9. Data quality and reproducibility

| Check | Validated result |
|---|---:|
| Original raw records | 100,000 |
| Invalid chronological records rejected | 73 |
| Duplicate rows removed | 1 |
| Final cleaned records / distinct keys | 99,926 |
| Final fields | 33 |
| Missing keys | 0 |
| Invalid date-order flags | 0 |
| Recorded closed | 72,326 |
| Not recorded closed | 27,600 |
| Valid resolution durations | 72,326 |
| Records with both coordinates | 98,378 |
| Records eligible for named-borough map | 98,372 |

**Reusable pipeline validation:** both the 1,000-row test and original 99,926-row replay passed CSV, staging and final-table validation. The original and replay tables matched 99,926 unique keys with **zero rows containing field differences** under the comparison in `sql/pipeline_validation.sql` (text/identifier/date comparison and small floating-point tolerances for coordinates and durations).

The quality report and final 33-field data dictionary record the transformations, data types and missingness. Load-specific validation reports are generated in `logs/`.

## 10. Dashboard and analyst investigations

| Page | Investigations |
|---|---|
| Dashboard Overview | Total distinct requests, status, daily trends, borough and complaint summaries |
| Complaint Analytics | Tasks 02, 09, 15: complaint volume, category medians and volume/duration priority |
| Agency Analytics | Tasks 03, 10: agency workload and agency resolution duration |
| Temporal Analytics | Tasks 05, 06: monthly, daily, weekday and hourly demand |
| Resolution Analytics | Tasks 07, 08, 11, 12, 14: status, statistics, IQR, distribution and closure comparison |
| Geographic Analytics | Tasks 04, 13: borough counts, coordinate completeness and complaint concentration |

The geographic page aggregates requests by grid cell for responsive visualization. It reports coordinate coverage and excludes missing/out-of-range coordinates or unspecified boroughs from the named-borough map.

### Five dashboard KPIs (original, unfiltered snapshot)

| KPI | Result | Definition |
|---|---:|---|
| Total requests | 99,926 | Distinct request identifiers |
| Recorded closure rate | 72.38% | Rows with a recorded closure divided by filtered rows |
| Open requests | 27,600 | Rows without recorded closure, including other non-Closed statuses |
| Median resolution | 2.57 hours | Median of valid recorded durations |
| Over 72 hours | 8.92% | Valid durations strictly greater than 72 hours divided by all valid durations |

## 11. Findings

- Illegal Parking is the leading complaint category (18,321 requests); HEAT/HOT WATER follows (11,766).
- NYPD (42,970) and HPD (27,795) collectively account for 70.82% of all recorded requests.
- Brooklyn has the largest borough request count (32,548).
- Queens has the highest recorded closure share among the five named boroughs (77.72%), while the Bronx has the lowest (66.65%).
- Mean recorded duration is 18.58 hours, compared with a median of 2.57 hours. Skewness of 2.36 indicates a right-skewed distribution.
- IQR screening identifies 9,868 durations (13.64% of valid durations) above approximately 50.91 hours.
- HEAT/HOT WATER and UNSANITARY CONDITION combine substantial volumes with relatively long recorded median durations and are reasonable categories for further investigation.

### 11.1 Operational Recommendations

- **Complaint prioritization:** Investigate HEAT/HOT WATER
  and UNSANITARY CONDITION complaints because of their
  combination of substantial request volumes and longer
  recorded resolution durations.

- **Agency workload planning:** Review resource allocation
  and request-handling capacity within NYPD and HPD,
  which collectively account for 70.82% of requests
  in the analyzed snapshot.

- **Borough-level investigation:** Examine the factors
  contributing to differences in recorded closure rates
  between Queens and the Bronx, considering complaint
  mix and request age before drawing performance conclusions.

- **Long-duration request monitoring:** Establish a review
  mechanism for requests with recorded resolution durations
  exceeding 72 hours and investigate recurring causes
  of extended processing times.

- **Temporal resource planning:** Use weekday and hourly
  request patterns to support staffing discussions.
  Validate these patterns using a longer observation period
  before implementing operational changes.

- **Geographic planning:** Use complaint concentration maps
  to identify locations requiring further investigation.
  Incorporate population and area normalization before
  comparing underlying complaint prevalence.

### 11.2 Conclusion

Urban Pulse demonstrates an end-to-end civic analytics
solution integrating API-based data acquisition, Python
data preparation, statistical analysis, validated MySQL
storage, SQL investigations and interactive Streamlit
visualization.

The project successfully transformed 100,000 raw service
requests into 99,926 validated analytical records and
demonstrated reproducibility through independent
pipeline replay and database validation.

The analytical findings provide a foundation for
understanding complaint demand, recorded resolution
patterns, agency workload and geographic concentration.
They support further operational investigation while
recognizing the limitations of a short, row-limited
observational dataset.

## 12. Limitations and responsible interpretation

- The extraction is row-limited, covers only a portion of November 2026 and includes partial dates. Weekday comparisons are affected by unequal calendar coverage; a single month cannot establish seasonality.
- Requests reflect reporting behavior rather than the prevalence of underlying city problems. Borough counts are not normalized by population or area.
- Recorded closure is based on the recorded closure date; it is not an independent measure of service completion, agency performance or citizen satisfaction.
- Resolution-duration analyses exclude requests without valid recorded closure, potentially underrepresenting ongoing cases.
- The 72-hour KPI threshold is project-defined, not an official NYC service-level standard. The IQR fence is an exploratory statistical criterion, not a service standard. Statistical outliers are retained for investigation.
- Coordinate presence does not establish geocoding accuracy. Geographic concentration is based on request counts rather than population-normalized rates.
- The public source changes over time. Never treat newly extracted results as equivalent to the saved original snapshot without validating them.

## 13. Repository and submission hygiene

Keep source code, notebooks, SQL, theme configuration, safe example configuration and documentation in version control. Do not commit `.env`, virtual environments, caches, credentials, large raw or cleaned tables, or unrestricted copies of address-level records. The original snapshot can be supplied privately if required and permitted by the evaluator. Keep the public source URL and extraction instructions available for reproducibility. Review notebook outputs and generated reports for unintended personal or configuration data before sharing.

## 14. Author

Sivaraman  
Data Analytics Capstone Project
