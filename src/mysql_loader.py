"""Urban Pulse: validated MySQL snapshot loader.

Default destination: service_requests_test. The dashboard's live table is
protected unless --target service_requests AND --publish-live are supplied.
Existing tables require the additional --replace-existing confirmation.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import time
import uuid

import numpy as np
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[1]
TARGETS = ("service_requests_test", "service_requests_replay", "service_requests")
COLUMNS = [
    "unique_key", "complaint_type", "descriptor", "agency", "agency_name",
    "location_type", "created_date", "closed_date", "due_date",
    "resolution_action_updated_date", "borough", "incident_zip", "city",
    "incident_address", "street_name", "latitude", "longitude",
    "community_board", "status", "original_status", "resolution_description",
    "open_data_channel_type", "cross_street_1", "cross_street_2",
    "park_facility_name", "park_borough", "is_closed", "resolution_hours",
    "created_year", "created_month", "created_weekday", "created_hour",
    "invalid_date_order",
]
DATE_COLUMNS = ["created_date", "closed_date", "due_date",
                "resolution_action_updated_date"]
INT_COLUMNS = ["unique_key", "created_year", "created_month", "created_hour"]
NUMERIC_COLUMNS = ["latitude", "longitude", "resolution_hours"]
BOOL_COLUMNS = ["is_closed", "invalid_date_order"]
VARCHAR_LIMITS = {
    "complaint_type": 100, "descriptor": 150, "agency": 20,
    "agency_name": 100, "location_type": 100, "borough": 30,
    "incident_zip": 5, "city": 50, "incident_address": 150,
    "street_name": 100, "community_board": 50, "status": 30,
    "original_status": 30, "open_data_channel_type": 30,
    "cross_street_1": 100, "cross_street_2": 100, "park_facility_name": 100,
    "park_borough": 30, "created_weekday": 15,
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def prepare_csv(input_path):
    """Read and validate the 33-field cleaned snapshot without a database."""
    df = pd.read_csv(input_path, dtype="string")
    require(not df.empty, "Input CSV contains no records.")
    missing = set(COLUMNS) - set(df.columns)
    extra = set(df.columns) - set(COLUMNS)
    require(not missing and not extra, f"Schema mismatch. Missing {sorted(missing)}; extra {sorted(extra)}")
    df = df[COLUMNS].copy()

    for col in DATE_COLUMNS:
        df[col] = pd.to_datetime(df[col], errors="raise", format="mixed")
        require((df[col].dropna().dt.microsecond.eq(0) &
                 df[col].dropna().dt.nanosecond.eq(0)).all(),
                f"{col} has fractional seconds not supported by the existing DATETIME schema.")
    for col in INT_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="raise").astype("Int64")
    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="raise")
        require(np.isfinite(df[col].dropna().to_numpy(dtype=float)).all(),
                f"{col} contains infinite values.")
    for col in BOOL_COLUMNS:
        df[col] = df[col].str.strip().str.lower().map({
            "true": 1, "false": 0, "1": 1, "0": 0
        })
        require(df[col].notna().all(), f"{col} contains missing or invalid Boolean values.")
        df[col] = df[col].astype("int64")

    require(df["unique_key"].notna().all() and df["unique_key"].is_unique,
            "Identifier validation failed.")
    require(df["unique_key"].gt(0).all(), "Request identifiers must be positive.")
    require(df["created_date"].notna().all(), "Missing creation timestamps.")
    require(df["invalid_date_order"].eq(0).all(), "Invalid date-order flags remain.")
    require(not (df["closed_date"].notna() & (df["closed_date"] < df["created_date"])).any(),
            "At least one closure timestamp precedes creation.")
    require(df["status"].notna().all(), "Missing standardized statuses.")
    require(df["is_closed"].eq(df["closed_date"].notna().astype(int)).all(),
            "Closure flag and closed date do not agree.")
    require(df["is_closed"].eq(df["status"].eq("Closed").astype(int)).all(),
            "Standardized status and closure flag do not agree.")
    duration = (df["closed_date"] - df["created_date"]).dt.total_seconds() / 3600
    require(np.allclose(df["resolution_hours"].to_numpy(dtype=float, na_value=np.nan),
                        duration.to_numpy(dtype=float, na_value=np.nan), equal_nan=True),
            "Calculated and stored resolution hours do not agree.")
    require(df["created_year"].eq(df["created_date"].dt.year).fillna(False).all(),
            "Created year is inconsistent with creation timestamp.")
    require(df["created_month"].eq(df["created_date"].dt.month).fillna(False).all(),
            "Created month is inconsistent with creation timestamp.")
    require(df["created_hour"].eq(df["created_date"].dt.hour).fillna(False).all(),
            "Created hour is inconsistent with creation timestamp.")
    require(df["created_weekday"].eq(df["created_date"].dt.day_name()).fillna(False).all(),
            "Created weekday is inconsistent with creation timestamp.")
    require(df["incident_zip"].dropna().str.fullmatch(r"[0-9]{5}").all(),
            "One or more non-null ZIP codes are not five digits.")
    for col, limit in VARCHAR_LIMITS.items():
        require(not df[col].str.len().gt(limit).fillna(False).any(),
                f"{col} exceeds the existing MySQL VARCHAR({limit}) schema.")
    require(not any(len(value.encode("utf-8")) > 65535
                    for value in df["resolution_description"].dropna()),
            "A resolution description exceeds MySQL TEXT capacity.")

    expected = {
        "total_records": len(df),
        "unique_records": int(df["unique_key"].nunique()),
        "missing_keys": 0,
        "missing_created_dates": 0,
        "closed_records": int(df["is_closed"].eq(1).sum()),
        "open_records": int(df["is_closed"].eq(0).sum()),
        "valid_resolution_records": int(df["resolution_hours"].notna().sum()),
        "invalid_date_records": 0,
        "status_mismatches": 0,
        "duration_mismatches": 0,
    }
    return df, expected


def sql_identifier(name):
    require(re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]{0,63}", name) is not None,
            "Unsafe SQL table identifier.")
    return f"`{name}`"


def ddl_for_table(schema, name):
    """Use the exact checked-in schema, changing only the table identifier."""
    marker = "CREATE TABLE IF NOT EXISTS service_requests"
    require(schema.count(marker) == 1, "sql/schema.sql has an unexpected CREATE TABLE statement.")
    return schema.replace(marker, f"CREATE TABLE IF NOT EXISTS {sql_identifier(name)}", 1)


def mysql_value(value):
    if pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    if isinstance(value, np.generic):
        return value.item()
    return value


def run_database_load(df, expected, target, batch_size, replace_existing, schema_path):
    """Use per-run staging, bounded transient retries and atomic InnoDB publishing."""
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError
    from src.db_connection import get_engine

    schema = schema_path.read_text(encoding="utf-8")
    stage = f"{target}_stage_{uuid.uuid4().hex[:8]}"
    target_sql = sql_identifier(target)
    stage_sql = sql_identifier(stage)
    column_sql = ", ".join(f"`{c}`" for c in COLUMNS)
    placeholders = ", ".join(f":{c}" for c in COLUMNS)
    insert_stage = text(f"INSERT INTO {stage_sql} ({column_sql}) VALUES ({placeholders})")

    def table_info(conn, name):
        return conn.execute(text("""
            SELECT ENGINE, TABLE_TYPE FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :name
        """), {"name": name}).first()

    def column_signature(conn, name):
        return [tuple(row) for row in conn.execute(text("""
            SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_KEY,
                   CHARACTER_SET_NAME, COLLATION_NAME
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :name
            ORDER BY ORDINAL_POSITION
        """), {"name": name})]

    def metrics(conn, name):
        table = sql_identifier(name)
        row = conn.execute(text(f"""
            SELECT COUNT(*) AS total_records,
                   COUNT(DISTINCT unique_key) AS unique_records,
                   COALESCE(SUM(unique_key IS NULL), 0) AS missing_keys,
                   COALESCE(SUM(created_date IS NULL), 0) AS missing_created_dates,
                   COALESCE(SUM(is_closed = 1), 0) AS closed_records,
                   COALESCE(SUM(is_closed = 0), 0) AS open_records,
                   COUNT(resolution_hours) AS valid_resolution_records,
                   COALESCE(SUM(CASE WHEN invalid_date_order <> 0
                         OR closed_date < created_date THEN 1 ELSE 0 END), 0) AS invalid_date_records,
                   COALESCE(SUM(CASE WHEN status IS NULL
                         OR is_closed <> (closed_date IS NOT NULL)
                         OR is_closed <> (status = 'Closed')
                         THEN 1 ELSE 0 END), 0) AS status_mismatches,
                   COALESCE(SUM(CASE WHEN (closed_date IS NULL AND resolution_hours IS NOT NULL)
                         OR (closed_date IS NOT NULL AND resolution_hours IS NULL)
                         OR resolution_hours < 0 THEN 1 ELSE 0 END), 0) AS duration_mismatches
            FROM {table}
        """)).mappings().one()
        return {key: int(value) for key, value in row.items()}

    def validate(metrics_found, phase):
        differences = {k: (expected[k], metrics_found.get(k))
                       for k in expected if expected[k] != metrics_found.get(k)}
        require(not differences, f"{phase} validation failed (expected, actual): {differences}")

    engine = get_engine()
    result = None
    # Advisory lock serializes this loader's operations targeting the same table.
    with engine.connect() as conn:
        db_name = conn.execute(text("SELECT DATABASE()")).scalar()
        lock_name = "urban_pulse_" + hashlib.sha256(
            f"{db_name}:{target}".encode()
        ).hexdigest()[:40]
        locked = conn.execute(text("SELECT GET_LOCK(:name, 10)"),
                              {"name": lock_name}).scalar()
        conn.commit()
        require(locked == 1, f"Could not acquire loader lock for {target}.")
        stage_created = False
        try:
            # DDL is separate from DML: MySQL DDL can implicitly commit.
            with conn.begin():
                existing = table_info(conn, target)
                require(not existing or replace_existing,
                        f"{target} already exists. Choose a different test target or explicitly use --replace-existing.")
                if existing:
                    require(str(existing[0]).upper() == "INNODB" and existing[1] == "BASE TABLE",
                            f"{target} must be an InnoDB base table.")
                sql_mode = str(conn.execute(text("SELECT @@SESSION.sql_mode")).scalar())
                require("STRICT_TRANS_TABLES" in sql_mode or "STRICT_ALL_TABLES" in sql_mode,
                        "MySQL session is not in strict mode; use a strict session to avoid silent truncation.")
                conn.execute(text(ddl_for_table(schema, stage)))
                stage_created = True
                require(str(table_info(conn, stage)[0]).upper() == "INNODB",
                        "Staging table is not InnoDB.")
                if existing:
                    require(column_signature(conn, target) == column_signature(conn, stage),
                            "Existing target schema differs from the staging schema.")

            # Retry only transactional deadlocks/lock wait timeouts during staging.
            stage_metrics = None
            for attempt in range(1, 4):
                try:
                    with conn.begin():
                        conn.execute(text(f"DELETE FROM {stage_sql}"))
                        for start in range(0, len(df), batch_size):
                            chunk = df.iloc[start:start + batch_size]
                            records = [dict(zip(COLUMNS, map(mysql_value, row)))
                                       for row in chunk.itertuples(index=False, name=None)]
                            conn.execute(insert_stage, records)
                            print(f"Staged {min(start + len(chunk), len(df)):,} / {len(df):,} rows")
                        stage_metrics = metrics(conn, stage)
                        validate(stage_metrics, "Staging")
                    break
                except DBAPIError as exc:
                    error_code = getattr(exc.orig, "args", (None,))[0]
                    if error_code not in (1205, 1213) or attempt == 3:
                        raise
                    print(f"Transient staging database error; retry {attempt + 1}/3.")
                    time.sleep(2 ** (attempt - 1))

            print("STAGING VALIDATION: PASSED")
            print(json.dumps(stage_metrics, indent=2))

            # The target is created only after staging passes, if absent.
            # CREATE TABLE is intentionally outside the publishing transaction.
            with conn.begin():
                conn.execute(text(ddl_for_table(schema, target)))
                require(column_signature(conn, target) == column_signature(conn, stage),
                        "Target schema does not match validated staging schema.")
                require(str(table_info(conn, target)[0]).upper() == "INNODB",
                        "Target must use InnoDB.")
            # Atomic DELETE + INSERT + validation; any failure rolls back.
            # Never retry publishing after an ambiguous connection failure.
            with conn.begin():
                if not replace_existing:
                    require(conn.execute(text(f"SELECT COUNT(*) FROM {target_sql}")).scalar() == 0,
                            "Target unexpectedly contains records; refusing to replace.")
                conn.execute(text(f"DELETE FROM {target_sql}"))
                conn.execute(text(
                    f"INSERT INTO {target_sql} ({column_sql}) SELECT {column_sql} FROM {stage_sql}"
                ))
                final_metrics = metrics(conn, target)
                validate(final_metrics, "Final table")
                missing_keys = int(conn.execute(text(f"""
                    SELECT COUNT(*) FROM {stage_sql} s
                    LEFT JOIN {target_sql} t ON s.unique_key = t.unique_key
                    WHERE t.unique_key IS NULL
                """)).scalar())
                extra_keys = int(conn.execute(text(f"""
                    SELECT COUNT(*) FROM {target_sql} t
                    LEFT JOIN {stage_sql} s ON t.unique_key = s.unique_key
                    WHERE s.unique_key IS NULL
                """)).scalar())
                comparisons = " AND ".join(f"(s.`{c}` <=> t.`{c}`)" for c in COLUMNS)
                changed_rows = int(conn.execute(text(f"""
                    SELECT COUNT(*) FROM {stage_sql} s
                    JOIN {target_sql} t ON s.unique_key = t.unique_key
                    WHERE NOT ({comparisons})
                """)).scalar())
                require(missing_keys == extra_keys == changed_rows == 0,
                        "Staging-to-final comparison failed; publishing rolled back.")
                result = {
                    "database": db_name, "target_table": target,
                    "expected": expected, "staging": stage_metrics,
                    "final": final_metrics, "missing_from_final": missing_keys,
                    "extra_in_final": extra_keys, "mismatched_rows": changed_rows,
                    "validation": "PASSED",
                }
            print("FINAL TABLE VALIDATION: PASSED")
            print(json.dumps(final_metrics, indent=2))
        finally:
            # This is a unique staging table generated by this run, never live data.
            try:
                if stage_created:
                    with conn.begin():
                        conn.execute(text(f"DROP TABLE IF EXISTS {stage_sql}"))
            except Exception as cleanup_error:
                print(f"Warning: staging cleanup failed for {stage}: {cleanup_error}")
            finally:
                try:
                    conn.execute(text("SELECT RELEASE_LOCK(:name)"), {"name": lock_name})
                    conn.commit()
                except Exception:
                    pass
    engine.dispose()
    return result


def main():
    parser = argparse.ArgumentParser(description="Urban Pulse MySQL staging and validation loader")
    parser.add_argument("--input", required=True, type=Path, help="Cleaned 33-field CSV")
    parser.add_argument("--target", choices=TARGETS, default="service_requests_test")
    parser.add_argument("--batch-size", type=int, default=2000)
    parser.add_argument("--schema", type=Path, default=PROJECT_DIR / "sql" / "schema.sql")
    parser.add_argument("--validate-only", action="store_true", help="Validate CSV without connecting to MySQL")
    parser.add_argument("--replace-existing", action="store_true", help="Authorize replacement of existing target rows")
    parser.add_argument("--publish-live", action="store_true", help="Explicitly authorize using the dashboard's live table")
    args = parser.parse_args()
    if args.batch_size <= 0:
        parser.error("--batch-size must be positive.")
    if args.target == "service_requests" and not args.publish_live and not args.validate_only:
        parser.error("Live-table publication is blocked unless --publish-live is explicitly supplied.")
    if args.publish_live and args.target != "service_requests":
        parser.error("--publish-live requires --target service_requests.")
    if not args.input.is_file():
        parser.error(f"Input CSV not found: {args.input}")

    df, expected = prepare_csv(args.input)
    print("CSV VALIDATION: PASSED")
    print(json.dumps(expected, indent=2))
    if args.validate_only:
        return

    require(args.schema.is_file(), f"Schema file not found: {args.schema}")
    logs_dir = PROJECT_DIR / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    result = run_database_load(df, expected, args.target, args.batch_size,
                               args.replace_existing, args.schema)
    result["source_csv"] = str(args.input.resolve())
    result["completed_utc"] = datetime.now(timezone.utc).isoformat()
    run_id = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    report_path = logs_dir / f"mysql_load_{args.target}_{run_id}.json"
    with report_path.open("x", encoding="utf-8") as file:
        json.dump(result, file, indent=2)
    print(f"MySQL loading completed successfully: {args.target}")
    print(f"Validation report: {report_path}")


if __name__ == "__main__":
    main()
