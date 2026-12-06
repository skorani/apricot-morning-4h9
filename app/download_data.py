"""Download the TMDB 5000 dataset from Kaggle into the data folder."""
import logging
import shutil
from pathlib import Path

import kagglehub

DATASET = "tmdb/tmdb-movie-metadata"
FILES = ("tmdb_5000_movies.csv", "tmdb_5000_credits.csv")
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

logger = logging.getLogger(__name__)


def download_data(data_dir: Path = DATA_DIR) -> None:
    """Download the dataset and copy the two CSV files into data_dir."""
    data_dir.mkdir(parents=True, exist_ok=True)
    source = Path(kagglehub.dataset_download(DATASET))
    for name in FILES:
        src = source / name
        if not src.exists():
            raise FileNotFoundError(f"{name} was not found in {source}")
        shutil.copy(src, data_dir / name)
        logger.info("Copied %s to %s", name, data_dir)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    download_data()