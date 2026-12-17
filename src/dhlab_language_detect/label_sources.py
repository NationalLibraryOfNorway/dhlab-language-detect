import logging
from collections import defaultdict
from pathlib import Path

import pandas as pd

from dhlab_language_detect.language_codes import (
    describe_language_code,
    library_sami_language_codes,
)
from dhlab_language_detect.models import language_detection_models

logger = logging.getLogger(__name__)

label_sources = ["library"] + language_detection_models
label_columns = [f"{source} language code" for source in label_sources]
metadata_columns = ["title", "year", "library_languages", "names", "dhlabid", "urn"]


def majority_language(language_statistics_tokens: dict[str, float]) -> str:
    # Codes that map to the same ISO 639-3 code get their shares summed
    mapped = defaultdict(float)
    for language, share in language_statistics_tokens.items():
        mapped[describe_language_code(language)["ISO 639-3 code"]] += share
    return max(mapped, key=mapped.get)


def books_with_sami_label(metadata_file: Path) -> pd.DataFrame:
    # One "<source> language code" column per label source, for the books where at
    # least one source gives a Sámi label. metadata_file is the output of
    # scripts/03_catalogue_languages_vs_detected_languages/05_filter_library_metadata.py
    assert metadata_file.exists(), (
        f"{metadata_file} does not exist, run the scripts in "
        "scripts/03_catalogue_languages_vs_detected_languages first"
    )

    df = pd.read_json(metadata_file, lines=True, orient="records")

    for model in language_detection_models:
        detect_file = Path(f"data/language_statistics_{model}.jsonl")
        assert detect_file.exists(), (
            f"{detect_file} does not exist, can't use {model} as a label source"
        )
        detect_df = pd.read_json(detect_file, lines=True, orient="records")
        # The statistics files only have books where the model found a Sámi
        # paragraph, so books not in the file get a missing label
        predicted = pd.Series(
            detect_df.language_statistics_tokens.apply(majority_language).values,
            index=detect_df.dhlabid,
        )
        df[f"{model} language code"] = df.dhlabid.map(predicted)

    df = df[df[label_columns].isin(library_sami_language_codes).any(axis=1)].copy()
    logger.info(
        "%d books with a Sámi label from at least one of %s",
        len(df),
        ", ".join(label_sources),
    )
    return df
