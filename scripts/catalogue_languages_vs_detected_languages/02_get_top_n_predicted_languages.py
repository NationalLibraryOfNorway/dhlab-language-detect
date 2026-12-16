import logging
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd
from tqdm import tqdm

from dhlab_language_detect.language_codes import describe_language_code

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def get_top_n_langs(predicted_lang_dict: dict[str, float], n: int) -> list[str]:
    langs, _scores = zip(
        *sorted(predicted_lang_dict.items(), key=(lambda tup: tup[1]), reverse=True)
    )
    return langs[:n]


def map_language_statistics(language_statistics: dict[str, float]) -> dict[str, float]:
    # Codes that map to the same ISO 639-3 code get their shares summed
    mapped = defaultdict(float)
    for lang, share in language_statistics.items():
        mapped[describe_language_code(lang)["ISO 639-3 code"]] += share
    return dict(mapped)


if __name__ == "__main__":
    n = 7
    columns_to_keep = [
        "dhlabid",
        "title",
        "year",
        "library_languages",
        f"top_{n}_predicted_languages_tokens",
        f"top_{n}_predicted_languages_paragraphs",
    ]

    metadata_file = Path("data/library_metadata.jsonl")

    output_dir = Path("data/catalogue_languages_vs_detected_languages/")
    output_dir.mkdir(exist_ok=True)

    if not metadata_file.exists():
        logger.error(
            "%s does not exist, run the scripts in order of number prefixes",
            metadata_file,
        )
        sys.exit(1)

    df = pd.read_json(
        metadata_file,
        lines=True,
        orient="records",
    )

    # Filter out rows with no metadata and no language codes
    df = df[~df.library_languages.isna()]
    df = df[df.library_languages.apply(len) > 0]

    df["library_languages"] = df.library_languages.apply(
        lambda langs: sorted(
            {
                describe_language_code(lang, library_code=True)["ISO 639-3 code"]
                for lang in langs
            }
        )
    )

    language_detection_models = ["gielladetect", "glotlid"]

    for model in language_detection_models:
        detect_file = Path(f"data/language_statistics_{model}.jsonl")
        assert detect_file.exists(), (
            f"{detect_file} does not exist, can't compare detected languagess to library languages"
        )
        detect_df = pd.read_json(
            detect_file,
            lines=True,
            orient="records",
        )

        detect_df = df.merge(detect_df, on="dhlabid")

        for column in ["language_statistics_tokens", "language_statistics_paragraphs"]:
            detect_df[column] = detect_df[column].apply(map_language_statistics)

        top_n_paragraphs = []
        top_n_tokens = []

        for i, row in tqdm(
            detect_df.iterrows(),
            desc=f"Getting the top {n} predicted languages for each row)",
            total=len(detect_df),
        ):
            library_languages = set(row.library_languages)
            top_n_tokens.append(
                get_top_n_langs(predicted_lang_dict=row.language_statistics_tokens, n=n)
            )
            top_n_paragraphs.append(
                get_top_n_langs(
                    predicted_lang_dict=row.language_statistics_paragraphs, n=n
                )
            )

        detect_df[f"top_{n}_predicted_languages_tokens"] = top_n_tokens
        detect_df[f"top_{n}_predicted_languages_paragraphs"] = top_n_paragraphs

        detect_df = detect_df[columns_to_keep]

        outfile = output_dir / f"{model}_top_{n}_languages.jsonl"
        detect_df.to_json(outfile, lines=True, orient="records", index=False)
        logger.info(
            "Wrote top %d detected languages per book for model %s to %s",
            n,
            model,
            outfile,
        )
