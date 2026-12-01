
import argparse
import calendar
from datetime import date
from pathlib import Path

import pandas as pd
from pybaseball import statcast

ROOT = Path(__file__).resolve().parents[1]
RAW_ROOT = ROOT / "data" / "raw" / "statcast"


def parse_month(value):
    try:
        year, month = map(int, value.split("-"))
        return date(year, month, 1)
    except (ValueError, TypeError):
        raise argparse.ArgumentTypeError(
            "Month must be in YYYY-MM format, e.g. 2025-06"
        )


def ingest_month(month_start, force=False):
    year = month_start.year
    month = month_start.month

    last_day = calendar.monthrange(year, month)[1]

    start_date = month_start.isoformat()
    end_date = date(year, month, last_day).isoformat()

    output_dir = (
        RAW_ROOT
        / f"year={year}"
        / f"month={month:02d}"
    )

    output_file = output_dir / "pitches.parquet"

    if output_file.exists() and not force:
        print(f"Partition already exists: {output_file}")
        print("Skipping ingestion. Use --force to replace it.")
        return

    print(f"Downloading Statcast: {start_date} to {end_date}")

    df = statcast(
        start_dt=start_date,
        end_dt=end_date,
    )

    if df.empty:
        raise ValueError(
            f"No Statcast data returned for {year}-{month:02d}"
        )

    required_columns = {
        "game_pk",
        "at_bat_number",
        "pitch_number",
        "pitcher",
        "game_date",
        "description",
    }

    missing = required_columns - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing required Statcast columns: {missing}"
        )

    duplicate_count = df.duplicated(
        subset=[
            "game_pk",
            "at_bat_number",
            "pitch_number",
        ]
    ).sum()

    if duplicate_count:
        raise ValueError(
            f"Found {duplicate_count} duplicate pitch keys"
        )

    output_dir.mkdir(parents=True, exist_ok=True)

    temp_file = output_dir / "pitches.tmp.parquet"

    try:
        df.to_parquet(
            temp_file,
            index=False,
            compression="zstd",
        )

        temp_file.replace(output_file)
    finally:
        temp_file.unlink(missing_ok=True)

    print(f"Rows: {len(df):,}")
    print(f"Pitchers: {df['pitcher'].nunique():,}")
    print(f"Saved: {output_file}")


def main():
    parser = argparse.ArgumentParser(
        description="Ingest monthly MLB Statcast data"
    )

    parser.add_argument(
        "--month",
        type=parse_month,
        required=True,
        help="Reporting month in YYYY-MM format",
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help="Replace an existing partition",
    )

    args = parser.parse_args()

    ingest_month(args.month, force=args.force)


if __name__ == "__main__":
    main()
