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
            return {**metadata, "dhlabid": dhlabid}
    return {"dhlabid": dhlabid}


if __name__ == "__main__":
    # Input to this script is the output file from scripts/03_language_statistics_per_text.py
    input_file = Path("data/language_statistics_gielladetect.jsonl")
    output_file = Path("data/library_metadata.jsonl")
    max_workers = 8

    assert input_file.exists(), (
        f"{input_file} does not exist, run scripts/03_language_statistics_per_text.py first"
    )

    logger.info("Reading dhlabids")
    dhlabids = pd.read_json(input_file, lines=True, orient="records").dhlabid
    logger.info("Read %d dhlabids", len(dhlabids))

    with (
        output_file.open("w") as out_f,
        concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor,
    ):
        for metadata in tqdm(
            executor.map(get_metadata_for_dhlabid, dhlabids), total=len(dhlabids)
        ):
            out_f.write(json.dumps(metadata) + "\n")
    logger.info("Wrote %s", output_file)
