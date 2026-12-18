import json
import logging
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_fscore_support

from dhlab_language_detect.language_codes import (
    describe_language_code,
    library_sami_language_codes,
    model_sami_language_codes,
)
from dhlab_language_detect.models import language_detection_models

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def majority_language(language_statistics_tokens: dict[str, float]) -> str:
    # Codes that map to the same ISO 639-3 code get their shares summed
    mapped = defaultdict(float)
    for language, share in language_statistics_tokens.items():
        mapped[describe_language_code(language)["ISO 639-3 code"]] += share
    return max(mapped, key=mapped.get)


if __name__ == "__main__":
    metadata_file = Path("data/library_metadata.jsonl")
    data_dir = Path("data/catalogue_languages_vs_detected_languages")
    metadata_columns = ["title", "urn", "dhlabid"]

    assert metadata_file.exists(), (
        f"{metadata_file} does not exist, run the scripts in order of number prefixes"
    )

    df = pd.read_json(metadata_file, lines=True, orient="records")
    logger.info("%d books in %s", len(df), metadata_file)

    num_books = len(df)
    df = df[
        df.library_languages.apply(
            lambda languages: isinstance(languages, list) and len(languages) > 0
        )
    ]
    logger.info("Dropped %d books without library language codes", num_books - len(df))

    df["library_languages"] = df.library_languages.apply(
        lambda languages: sorted(
            {
                describe_language_code(language, library_code=True)["ISO 639-3 code"]
                for language in languages
            }
        )
    )

    num_books = len(df)
    df = df[df.library_languages.apply(len) == 1]
    logger.info(
        "Dropped %d books with more than one library language code",
        num_books - len(df),
    )
    df["library_language"] = df.library_languages.str[0]

    logger.info("%d single-language books left", len(df))

    # Scores for every Sámi language code that is used in the library metadata
    library_sami_languages_in_use = [
        code for code in library_sami_language_codes if code in set(df.library_language)
    ]

    for model in language_detection_models:
        detect_file = Path(f"data/language_statistics_{model}.jsonl")
        assert detect_file.exists(), (
            f"{detect_file} does not exist, can't compare detected languages to library languages"
        )
        detect_df = pd.read_json(detect_file, lines=True, orient="records")

        model_df = df.merge(detect_df, on="dhlabid")
        sami_language_codes = model_sami_language_codes[model]

        # The statistics files only have books where the model found a Sámi paragraph
        logger.info(
            "%s: dropped %d books that are not in %s",
            model,
            len(df) - len(model_df),
            detect_file,
        )

        model_df["predicted_language"] = model_df.language_statistics_tokens.apply(
            majority_language
        )
        agrees = model_df.library_language == model_df.predicted_language

        # Only books with a Sámi library code or a Sámi majority language
        is_sami = model_df.library_language.isin(
            library_sami_language_codes
        ) | model_df.predicted_language.isin(sami_language_codes)
        logger.info(
            "%s: %d books with Sámi library code or Sámi majority language, %d of them disagree",
            model,
            is_sami.sum(),
            (is_sami & ~agrees).sum(),
        )
        model_df = model_df[is_sami]
        agrees = agrees[is_sami]

        # nan (written as null) when a language is never in the library or never predicted
        precision, recall, f1, support = precision_recall_fscore_support(
            model_df.library_language,
            model_df.predicted_language,
            labels=library_sami_languages_in_use,
            average=None,
            zero_division=np.nan,
        )
        scores_file = data_dir / f"{model}_scores.json"
        with scores_file.open("w") as f:
            json.dump(
                {
                    language: {
                        "precision": None if np.isnan(p) else p,
                        "recall": None if np.isnan(r) else r,
                        "f1": None if np.isnan(f) else f,
                        "number_of_books_in_library": int(n),
                        "number_of_books_predicted": int(
                            (model_df.predicted_language == language).sum()
                        ),
                        "exists_in_model": language in sami_language_codes,
                    }
                    for language, p, r, f, n in zip(
                        library_sami_languages_in_use, precision, recall, f1, support
                    )
                },
                f,
                indent=4,
            )
        logger.info("Wrote %s", scores_file)

        disagreeing_df = model_df[~agrees].copy()
        disagreeing_df["books"] = disagreeing_df[metadata_columns].to_dict("records")
        disagreement_df = (
            disagreeing_df.groupby(["library_language", "predicted_language"])
            .agg(number_of_books=("books", "size"), books=("books", list))
            .reset_index()
            .rename(
                columns={
                    "library_language": "library_language_code",
                    "predicted_language": "predicted_language_code",
                }
            )
            .sort_values(
                ["number_of_books", "library_language_code", "predicted_language_code"],
                ascending=[False, True, True],
            )
        )
        outfile = data_dir / f"{model}_disagreeing_books.jsonl"
        disagreement_df.to_json(
            outfile, lines=True, orient="records", index=False, force_ascii=False
        )
        logger.info("Wrote %s", outfile)

