
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import requests
import logging
import time
# This code aims to download the flare catalogue from GOES 
# and the SRS catalogue from NOAA

# Project configuration
PROJECT_ROOT = Path(r"D:\IC-DeepLearning")
DATA_ROOT = PROJECT_ROOT / "solarflare_data_gathering" / "data" / "raw"

GOES_DIR = DATA_ROOT / "goes_flare_catalog"
SRS_DIR = DATA_ROOT / "noaa_srs"

START_YEAR = 2002
END_YEAR = 2010

GOES_BASE_URL = (
    "https://www.ngdc.noaa.gov/stp/space-weather/"
    "solar-data/solar-features/solar-flares/x-rays/goes/xrs/"
)

SRS_BASE_URL = (
    "https://www.ngdc.noaa.gov/stp/space-weather/"
    "swpc-products/daily_reports/solar_region_summaries/"
)

# Create directories
GOES_DIR.mkdir(parents=True, exist_ok=True)
SRS_DIR.mkdir(parents=True, exist_ok=True)

# Configure logging
LOG_DIR = PROJECT_ROOT / "solarflare_data_gathering" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    filename=LOG_DIR / "download_log.txt",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

def create_session():
    session = requests.Session()

    retry_strategy = Retry(
        total=5,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"]
    )

    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)

    return session


def download_file(url, destination):
    if destination.exists() and destination.stat().st_size > 0:
        return "EXISTS"

    try:
        session = create_session()

        response = session.get(url, timeout=30)

        if response.status_code == 404:
            return "MISSING"

        response.raise_for_status()

        if not response.content:
            return "EMPTY"

        destination.parent.mkdir(parents=True, exist_ok=True)

        temp_path = destination.with_suffix(destination.suffix + ".part")
        temp_path.write_bytes(response.content)
        temp_path.replace(destination)

        return "DOWNLOADED"

    except requests.RequestException as error:
        logging.error("%s | %s", url, error)
        return "ERROR"


def download_goes_catalog():
    print("Downloading GOES flare catalogs...")

    for year in range(START_YEAR, END_YEAR + 1):
        filename = f"goes-xrs-report_{year}.txt"
        url = GOES_BASE_URL + filename
        destination = GOES_DIR / filename

        status = download_file(url, destination)
        print(f"{year}: {status}")


def download_srs_file(date):
    year = date.year
    month = date.month
    filename = date.strftime("%Y%m%d") + "SRS.txt"

    url = (
        f"{SRS_BASE_URL}{year}/{month:02d}/{filename}"
    )

    destination = (
        SRS_DIR / str(year) / f"{month:02d}" / filename
    )

    status = download_file(url, destination)

    return date.strftime("%Y-%m-%d"), status


def download_srs_archive():
    from datetime import date, timedelta

    print("\nDownloading NOAA Solar Region Summaries...")

    start_date = date(START_YEAR, 1, 1)
    end_date = date(END_YEAR, 12, 31)

    dates = []
    current_date = start_date

    while current_date <= end_date:
        dates.append(current_date)
        current_date += timedelta(days=1)

    results = {
        "DOWNLOADED": 0,
        "EXISTS": 0,
        "MISSING": 0,
        "EMPTY": 0,
        "ERROR": 0
    }

    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [
            executor.submit(download_srs_file, date)
            for date in dates
        ]

        for future in as_completed(futures):
            date_string, status = future.result()
            results[status] += 1

    print("\nSRS download summary:")

    for status, count in results.items():
        print(f"{status}: {count}")

    logging.info("SRS results: %s", results)


if __name__ == "__main__":
    download_goes_catalog()
    download_srs_archive()

    print("\nRaw data collection completed.")
