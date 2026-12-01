
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_step(name, script, *args):
    print(f"\n{'=' * 60}", flush=True)
    print(f"Running: {name}", flush=True)
    print(f"{'=' * 60}", flush=True)

    if script == "-m":
        command = [sys.executable, "-m", *args]
    else:
        command = [
            sys.executable,
            str(ROOT / script),
            *args,
        ]   

    subprocess.run(
        command,
        cwd=ROOT,
        check=True,
    )

    print(f"Completed: {name}", flush=True)


def main():
    parser = argparse.ArgumentParser(
        description="Run the monthly Statcast data pipeline"
    )

    parser.add_argument(
        "--month",
        action="append",
        required=True,
        help="Reporting month (YYYY-MM). Repeat for multiple months.",
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help="Redownload existing raw partitions",
    )

    args = parser.parse_args()

    print("Starting monthly Statcast pipeline", flush=True)

    # Step 1: Ingest requested months.
    for month in args.month:
        ingest_args = ["--month", month]

        if args.force:
            ingest_args.append("--force")

        run_step(
            f"Ingest Statcast {month}",
            "src/ingest_statcast.py",
            *ingest_args,
        )

    # Step 2: Transform all available raw partitions.
    run_step(
        "Transform Statcast pitch details",
        "src/transform_statcast.py",
    )

    # Step 3: Build monthly aggregate datasets.
    run_step(
        "Build monthly pitcher aggregates",
        "src/build_monthly_aggregates.py",
    )

    # Step 4: Validate monthly datasets.
    run_step(
        "Validate monthly aggregates",
        "-m",
        "pytest",
        "tests/test_monthly_aggregates.py",
        "-v",
    )

    print(
        "\nMonthly Statcast pipeline completed successfully!",
        flush=True,
    )


if __name__ == "__main__":
    main()
