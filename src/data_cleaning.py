"""Urban Pulse: rebuild the analytical and cleaned NYC 311 snapshot.

Usage from the project root:
    python -m src.data_cleaning --input <raw.csv> --output-dir <new-directory>

The destination must not exist. This script never modifies the source CSV,
the original processed files, or MySQL.
"""
import argparse
from pathlib import Path

import pandas as pd


SOURCE_COLUMNS = [
    "unique_key", "complaint_type", "descriptor", "agency", "agency_name",
    "location_type", "created_date", "closed_date", "due_date",
    "resolution_action_updated_date", "borough", "incident_zip", "city",
    "incident_address", "street_name", "latitude", "longitude",
    "community_board", "status", "resolution_description",
    "open_data_channel_type", "cross_street_1", "cross_street_2",
    "park_facility_name", "park_borough",
]
DATE_COLUMNS = [
    "created_date", "closed_date", "due_date",
    "resolution_action_updated_date",
]
DERIVED_COLUMNS = [
    "is_closed", "resolution_hours", "created_year", "created_month",
    "created_weekday", "created_hour", "invalid_date_order",
]
FINAL_COLUMNS = SOURCE_COLUMNS + DERIVED_COLUMNS + ["original_status"]
TEXT_COLUMNS = [
    c for c in SOURCE_COLUMNS
    if c not in DATE_COLUMNS + ["unique_key", "incident_zip", "latitude", "longitude"]
] + ["created_weekday", "original_status"]


def clean_snapshot(input_path):
    """Return analytical data, accepted rows, rejects and validation artifacts."""
    raw = pd.read_csv(input_path, dtype="string")
    raw_count = len(raw)
    if raw.empty:
        raise ValueError("The raw snapshot contains no records.")
    missing = [c for c in SOURCE_COLUMNS if c not in raw.columns]
    essential_missing = {"unique_key", "created_date"} & set(missing)
    if essential_missing:
        raise ValueError(f"Missing required raw fields: {sorted(essential_missing)}")

    # API fields may be absent entirely when every value is null in a small batch.
    for column in missing:
        raw[column] = pd.Series(pd.NA, index=raw.index, dtype="string")
    df = raw[SOURCE_COLUMNS].copy()

    # Parse source dates and track failures rather than silently treating them as null.
    conversion_failures = {}
    for column in DATE_COLUMNS:
        original = df[column].str.strip().replace("", pd.NA)
        df[column] = pd.to_datetime(original, errors="coerce", format="mixed")
        conversion_failures[column] = original.notna() & df[column].isna()

    # Numeric key must be a positive integer representable in MySQL BIGINT.
    key_text = df["unique_key"].str.strip()
    key_num = pd.to_numeric(key_text, errors="coerce")
    valid_key = (
        key_text.str.fullmatch(r"[0-9]+").fillna(False)
        & key_num.notna()
        & key_num.gt(0)
        & key_num.le(9223372036854775807)
    ).fillna(False)
    df["unique_key"] = key_num.where(valid_key).astype("Int64")

    # Notebook 01 feature engineering and geographic conversions.
    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    df["invalid_date_order"] = (
        df["created_date"].notna()
        & df["closed_date"].notna()
        & (df["closed_date"] < df["created_date"])
    )
    df["is_closed"] = df["closed_date"].notna()
    df["resolution_hours"] = (
        (df["closed_date"] - df["created_date"]).dt.total_seconds() / 3600
    ).mask(df["invalid_date_order"])
    df["created_year"] = df["created_date"].dt.year.astype("Int64")
    df["created_month"] = df["created_date"].dt.month.astype("Int64")
    df["created_weekday"] = df["created_date"].dt.day_name().astype("string")
    df["created_hour"] = df["created_date"].dt.hour.astype("Int64")
    analytical = df[SOURCE_COLUMNS + DERIVED_COLUMNS].copy()

    # Notebook 02 rejects impossible chronology. Additional input validation
    # rejects unusable keys, creation dates and nonblank unparseable close dates.
    reason = pd.Series("", index=df.index, dtype="string")
    for condition, label in [
        (~valid_key, "Missing or invalid unique_key"),
        (df["created_date"].isna(), "Missing or invalid created_date"),
        (conversion_failures["closed_date"], "Unparseable closed_date"),
        (df["invalid_date_order"], "closed_date is earlier than created_date"),
    ]:
        reason.loc[reason.eq("") & condition] = label

    rejected = analytical.loc[reason.ne("")].copy()
    rejected["rejection_reason"] = reason.loc[rejected.index]
    accepted = analytical.loc[reason.eq("")].copy()
    accepted["original_status"] = accepted["status"].copy()

    # Preserve notebook's keep-first duplicate policy and log dropped rows separately.
    duplicate_mask = accepted["unique_key"].duplicated(keep="first")
    duplicate_rows = accepted.loc[duplicate_mask].copy()
    duplicate_rows["rejection_reason"] = "Duplicate unique_key (kept first valid row)"
    cleaned = accepted.loc[~duplicate_mask].copy()

    # Normalize text whitespace and preserve meaningful missing values.
    for column in TEXT_COLUMNS:
        cleaned[column] = (
            cleaned[column].astype("string")
            .str.replace(r"\s+", " ", regex=True)
            .str.strip()
            .replace("", pd.NA)
        )

    # Recorded closure controls the standardized status. Retain original_status.
    # For future snapshots, inconsistent source Closed / missing statuses without
    # a closure date are mapped to Open as well; the original value is retained.
    closed_mask = cleaned["closed_date"].notna()
    status_normalized = cleaned["status"].str.casefold()
    no_closure_status_fix = (
        ~closed_mask
        & (status_normalized.isin(["closed", "unspecified"]) | status_normalized.isna())
    )
    cleaned.loc[closed_mask, "status"] = "Closed"
    cleaned.loc[no_closure_status_fix, "status"] = "Open"

    # ZIP code is an identifier, not a measurement. Reject unsuitable ZIP values
    # at the field level (not the entire request) and preserve leading zeroes.
    zip_num = pd.to_numeric(cleaned["incident_zip"], errors="coerce")
    valid_zip = (
        zip_num.notna() & zip_num.between(0, 99999) & zip_num.mod(1).eq(0)
    ).fillna(False)
    invalid_zip_count = int((cleaned["incident_zip"].notna() & ~valid_zip).sum())
    cleaned["incident_zip"] = (
        zip_num.where(valid_zip).astype("Int64").astype("string").str.zfill(5)
    )

    # Match the existing final schema and recalculate durations after filtering.
    cleaned["is_closed"] = cleaned["closed_date"].notna()
    cleaned["resolution_hours"] = (
        (cleaned["closed_date"] - cleaned["created_date"])
        .dt.total_seconds() / 3600
    )
    cleaned = cleaned[FINAL_COLUMNS].copy()

    # Final acceptance checks; out-of-range coordinates are reported, retained
    # for audit, and excluded by the dashboard's geographic validity filter.
    if cleaned.empty:
        raise ValueError("No valid records remain after cleaning.")
    if not cleaned["unique_key"].is_unique or cleaned["unique_key"].isna().any():
        raise ValueError("Identifier validation failed.")
    if cleaned["created_date"].isna().any() or cleaned["invalid_date_order"].any():
        raise ValueError("Date validation failed.")
    if not cleaned["is_closed"].eq(cleaned["status"].eq("Closed")).all():
        raise ValueError("Closure status validation failed.")
    if (cleaned["resolution_hours"].dropna() < 0).any():
        raise ValueError("Negative resolution duration remains.")
    if len(cleaned) + len(rejected) + len(duplicate_rows) != raw_count:
        raise ValueError("Row reconciliation failed.")
    if cleaned.columns.tolist() != FINAL_COLUMNS or len(FINAL_COLUMNS) != 33:
        raise ValueError("Final schema mismatch.")

    has_coordinates = cleaned["latitude"].notna() & cleaned["longitude"].notna()
    invalid_coordinates = (
        (cleaned["latitude"].notna() & ~cleaned["latitude"].between(-90, 90))
        | (cleaned["longitude"].notna() & ~cleaned["longitude"].between(-180, 180))
    )
    report_rows = [
        ("Raw records", raw_count),
        ("Raw columns", len(raw.columns) - len(missing)),
        ("Source fields absent and filled with null", ", ".join(missing) or "None"),
        ("Analytical columns", len(analytical.columns)),
        ("Rejected invalid records", len(rejected)),
        ("Rejected invalid date order (among rejects)", int(rejected["invalid_date_order"].sum())),
        ("Duplicate rows removed", len(duplicate_rows)),
        ("Cleaned records", len(cleaned)),
        ("Cleaned columns", len(cleaned.columns)),
        ("Missing unique keys", int(cleaned["unique_key"].isna().sum())),
        ("Duplicate unique keys", int(cleaned["unique_key"].duplicated().sum())),
        ("Invalid date order remaining", int(cleaned["invalid_date_order"].sum())),
        ("Recorded closed", int(cleaned["is_closed"].sum())),
        ("Not closed", int((~cleaned["is_closed"]).sum())),
        ("Valid resolution durations", int(cleaned["resolution_hours"].notna().sum())),
        ("Missing resolution durations", int(cleaned["resolution_hours"].isna().sum())),
        ("Records with coordinates", int(has_coordinates.sum())),
        ("Records without coordinates", int((~has_coordinates).sum())),
        ("Out-of-range coordinate records (retained)", int(invalid_coordinates.sum())),
        ("Invalid ZIP values made null", invalid_zip_count),
        ("Unclosed source status standardized to Open", int(no_closure_status_fix.sum())),
        ("Data retention percentage", round(len(cleaned) / raw_count * 100, 2)),
    ]
    report_rows.extend(
        (f"Parse failures: {column}", int(mask.sum()))
        for column, mask in conversion_failures.items()
    )
    report_rows.extend(
        (f"Rejection reason: {label}", int(count))
        for label, count in rejected["rejection_reason"].value_counts().items()
    )
    report = pd.DataFrame(report_rows, columns=["Validation", "Result"])
    profile = pd.DataFrame({
        "field_name": cleaned.columns,
        "data_type": [str(cleaned[c].dtype) for c in cleaned.columns],
        "missing_count": [int(cleaned[c].isna().sum()) for c in cleaned.columns],
        "missing_percentage": [round(cleaned[c].isna().mean() * 100, 2) for c in cleaned.columns],
    })
    return analytical, cleaned, rejected, duplicate_rows, report, profile


def main():
    parser = argparse.ArgumentParser(description="Urban Pulse NYC 311 snapshot cleaning")
    parser.add_argument("--input", type=Path, required=True, help="Raw CSV input")
    parser.add_argument("--output-dir", type=Path, required=True, help="New output folder (must not exist)")
    args = parser.parse_args()
    input_path = args.input.resolve()
    output_dir = args.output_dir.resolve()

    if not input_path.is_file():
        parser.error(f"Raw CSV does not exist: {input_path}")
    if output_dir.exists():
        parser.error(f"Output directory already exists; select a new directory: {output_dir}")

    analytical, cleaned, rejected, duplicates, report, profile = clean_snapshot(input_path)
    output_dir.mkdir(parents=True, exist_ok=False)

    for filename, frame in [
        ("nyc311_analytical.csv", analytical),
        ("nyc311_cleaned.csv", cleaned),
        ("nyc311_rejected_records.csv", rejected),
        ("nyc311_duplicate_records.csv", duplicates),
        ("data_quality_report.csv", report),
        ("nyc311_field_profile.csv", profile),
    ]:
        frame.to_csv(output_dir / filename, index=False)

    print("DATA CLEANING COMPLETED")
    print(f"Raw rows: {len(analytical):,}")
    print(f"Rejected invalid records: {len(rejected):,}")
    print(f"Duplicate rows removed: {len(duplicates):,}")
    print(f"Cleaned records: {len(cleaned):,}")
    print(f"Cleaned columns: {len(cleaned.columns)}")
    print("Validation: PASSED")
    print(f"Output directory: {output_dir}")


if __name__ == "__main__":
    main()
