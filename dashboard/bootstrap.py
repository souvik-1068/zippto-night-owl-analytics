
from pathlib import Path
from urllib.request import urlopen
import subprocess
import sys
import zipfile
import io
import shutil

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
DB_PATH = ROOT / "data/processed/zippto.duckdb"

DATASET_URL = (
    "https://d2ufls9ug2ki79.cloudfront.net/uploaded/"
    "1797833337810-zippto_night_owl_v1.1.zip"
)

REQUIRED_FILES = [
    "orders.csv",
    "customers.csv",
    "stores.csv",
    "riders.csv",
    "experiment_assignment.csv",
    "cost_sheet.json",
    "cost_rider_by_hour.csv"
]


def download_dataset():

    RAW.mkdir(parents=True, exist_ok=True)

    if all(
        (RAW / name).exists()
        for name in REQUIRED_FILES
    ):
        return

    with urlopen(DATASET_URL, timeout=90) as response:
        content = response.read(50 * 1024 * 1024 + 1)

    if len(content) > 50 * 1024 * 1024:
        raise ValueError("Dataset download is too large")

    with zipfile.ZipFile(io.BytesIO(content)) as archive:

        for name in REQUIRED_FILES:

            with archive.open(name) as source:
                with open(RAW / name, "wb") as target:
                    shutil.copyfileobj(source, target)


def initialise_database():

    if DB_PATH.exists():
        return DB_PATH

    download_dataset()

    scripts = [
        "src/clean_data.py",
        "src/build_database.py",
        "src/unit_economics.py"
    ]

    try:

        for script in scripts:

            subprocess.run(
                [sys.executable, str(ROOT / script)],
                cwd=ROOT,
                check=True
            )

    except Exception:

        DB_PATH.unlink(missing_ok=True)
        raise

    if not DB_PATH.exists():
        raise RuntimeError("Database creation failed")

    return DB_PATH
