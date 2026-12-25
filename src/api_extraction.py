import argparse
import json
import requests
import pandas as pd

from datetime import date, datetime, timezone
from pathlib import Path

from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


# --------------------------------------------------
# PROJECT CONFIGURATION
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parents[1]

RAW_DIR = PROJECT_DIR / "data" / "raw"

API_URL = (
    "https://data.cityofnewyork.us/resource/erm2-nwe9.json"
)


# --------------------------------------------------
# CREATE API SESSION WITH RETRY HANDLING
# --------------------------------------------------

def create_api_session():

    retry_strategy = Retry(
        total=5,
        backoff_factor=2,
        status_forcelist=[
            429,
            500,
            502,
            503,
            504
        ],
        allowed_methods=["GET"]
    )

    adapter = HTTPAdapter(
        max_retries=retry_strategy
    )

    session = requests.Session()

    session.mount("https://", adapter)

    return session


# --------------------------------------------------
# EXTRACT DATA
# --------------------------------------------------

def extract_records(
    row_limit,
    batch_size,
    end_date
):

    all_records = []

    offset = 0

    date_filter = (
        f"created_date < '{end_date.isoformat()}T00:00:00'"
    )

    with create_api_session() as session:

        while len(all_records) < row_limit:

            remaining = (
                row_limit - len(all_records)
            )

            current_batch = min(
                batch_size,
                remaining
            )

            parameters = {

                "$limit": current_batch,

                "$offset": offset,

                "$order": (
                    "created_date DESC, unique_key DESC"
                ),

                "$where": date_filter
            }

            response = session.get(
                API_URL,
                params=parameters,
                timeout=120
            )

            response.raise_for_status()

            batch_records = response.json()

            if not batch_records:

                print("No additional records available.")
                break

            all_records.extend(batch_records)

            offset += len(batch_records)

            print(
                f"Records collected: "
                f"{len(all_records):,} / {row_limit:,}"
            )

            if len(batch_records) < current_batch:

                print("End of available records reached.")
                break


    if not all_records:

        raise ValueError(
            "No records were returned by the API."
        )

    return pd.DataFrame(all_records)


# --------------------------------------------------
# GENERATE EXTRACTION METADATA
# --------------------------------------------------

def generate_metadata(
    df,
    row_limit,
    batch_size,
    end_date
):

    created_dates = pd.to_datetime(
        df["created_date"],
        errors="coerce"
    )

    metadata = {

        "dataset_name": "NYC 311 Service Requests",

        "dataset_id": "erm2-nwe9",

        "source": "NYC Open Data Socrata API",

        "api_url": API_URL,

        "extraction_timestamp_utc": (
            datetime.now(timezone.utc).isoformat()
        ),

        "requested_records": row_limit,

        "batch_size": batch_size,

        "end_date_exclusive": end_date.isoformat(),

        "ordering": (
            "created_date DESC, unique_key DESC"
        ),

        "records_collected": len(df),

        "columns_collected": len(df.columns),

        "unique_complaint_ids": int(
            df["unique_key"].nunique()
        ),

        "duplicate_complaint_ids": int(
            df["unique_key"].duplicated().sum()
        ),

        "missing_complaint_ids": int(
            df["unique_key"].isna().sum()
        ),

        "earliest_created_date": str(
            created_dates.min()
        ),

        "latest_created_date": str(
            created_dates.max()
        ),

        "invalid_created_dates": int(
            created_dates.isna().sum()
        ),

        "column_names": df.columns.tolist()
    }

    return metadata


# --------------------------------------------------
# SAVE NEW SNAPSHOT
# --------------------------------------------------

def save_snapshot(df, metadata):

    run_id = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    # Separate folder protects the original dataset
    output_dir = (
        RAW_DIR
        / "refresh"
        / run_id
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=False
    )

    data_path = (
        output_dir / "nyc311_raw.csv"
    )

    metadata_path = (
        output_dir / "nyc311_metadata.json"
    )

    df.to_csv(
        data_path,
        index=False
    )

    with open(
        metadata_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            metadata,
            file,
            indent=4
        )

    print("\nExtraction completed successfully.")

    print("Dataset shape:", df.shape)

    print("Raw data:", data_path)

    print("Metadata:", metadata_path)


# --------------------------------------------------
# COMMAND-LINE EXECUTION
# --------------------------------------------------

def main():

    parser = argparse.ArgumentParser(
        description="Urban Pulse NYC 311 API Extraction"
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=100000
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=5000
    )

    parser.add_argument(
        "--end-date",
        type=date.fromisoformat,
        required=True,
        help="Exclusive upper date in YYYY-MM-DD format"
    )

    args = parser.parse_args()

    if args.limit <= 0 or args.batch_size <= 0:

        parser.error(
            "Limit and batch size must be positive."
        )

    df = extract_records(
        row_limit=args.limit,
        batch_size=args.batch_size,
        end_date=args.end_date
    )

    metadata = generate_metadata(
        df=df,
        row_limit=args.limit,
        batch_size=args.batch_size,
        end_date=args.end_date
    )

    save_snapshot(
        df,
        metadata
    )


if __name__ == "__main__":

    main()