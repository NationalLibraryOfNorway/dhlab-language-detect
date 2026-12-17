import concurrent.futures
import json
import logging
from pathlib import Path

import pandas as pd
from tqdm import tqdm

from dhlab_language_detect.metadata import fetch_metadata, fetch_urn

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def get_metadata_for_dhlabid(dhlabid: str) -> dict:
    urn = fetch_urn(dhlabid)
    if urn is not None:
        metadata = fetch_metadata(urn)
        if metadata is not None:
            return {**metadata, "dhlabid": dhlabid, "urn": urn}
    return {"dhlabid": dhlabid}


if __name__ == "__main__":
    # Input to this script is the output of scripts/01_detect.py, one csv per database
    input_dir = Path("data/db_langs/")
    output_file = Path("data/library_metadata.jsonl")
    max_workers = 8

    csvs = sorted(input_dir.glob("*.csv"))
    assert csvs, f"No csv files in {input_dir}, run scripts/01_detect.py first"

    # The csvs have one row per paragraph, but we only need one lookup per book
    dhlabids = sorted(
        {
            dhlabid
            for csv_file in tqdm(csvs, desc="Reading dhlabids")
            for dhlabid in pd.read_csv(csv_file, usecols=["dhlabid"]).dhlabid
        }
    )
    logger.info("Read %d dhlabids from %d csv files", len(dhlabids), len(csvs))

    with (
        output_file.open("w") as out_f,
        concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor,
    ):
        for metadata in tqdm(
            executor.map(get_metadata_for_dhlabid, dhlabids), total=len(dhlabids)
        ):
            out_f.write(json.dumps(metadata) + "\n")
    logger.info("Wrote %s", output_file)
