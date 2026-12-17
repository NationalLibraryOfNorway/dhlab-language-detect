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

    # Special codes (mul, und, zxx and mis) are not languages
    num_books = len(df)
    df = df[
        df.library_language.apply(
            lambda language: describe_language_code(language)["scope"]
        )
        != "special"
    ]
    logger.info(
        "Dropped %d books with a special library language code", num_books - len(df)
    )
    logger.info("%d single-language books left", len(df))

    for model in language_detection_models:
        detect_file = Path(f"data/language_statistics_{model}.jsonl")
        assert detect_file.exists(), (
            f"{detect_file} does not exist, can't compare detected languages to library languages"
        )
        detect_df = pd.read_json(detect_file, lines=True, orient="records")

        model_df = df.merge(detect_df, on="dhlabid")
        # Scores only for the Sámi languages the model can predict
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

        # nan (written as null) when a language is never in the library or never predicted
        precision, recall, f1, support = precision_recall_fscore_support(
            model_df.library_language,
            model_df.predicted_language,
            labels=sami_language_codes,
            average=None,
            zero_division=np.nan,
        )
        scores_file = data_dir / f"{model}_scores.json"
        with scores_file.open("w") as f:
            json.dump(
                {
                    "number of books": len(model_df),
                    "number of agreements": int(agrees.sum()),
                    "accuracy": agrees.mean(),
                    "sami languages": {
                        language: {
                            "precision": None if np.isnan(p) else p,
                            "recall": None if np.isnan(r) else r,
                            "f1": None if np.isnan(f) else f,
                            "number of books in library": int(n),
                            "number of books predicted": int(
                                (model_df.predicted_language == language).sum()
                            ),
                        }
                        for language, p, r, f, n in zip(
                            sami_language_codes, precision, recall, f1, support
                        )
                    },
                },
                f,
                indent=4,
            )
        logger.info("Wrote %s", scores_file)

        is_sami = model_df.library_language.isin(
            library_sami_language_codes
        ) | model_df.predicted_language.isin(sami_language_codes)
        logger.info(
            "%s: %d books with Sámi library code or Sámi majority language, %d of them disagree",
            model,
            is_sami.sum(),
            (is_sami & ~agrees).sum(),
        )
        disagreement_df = (
            model_df[is_sami & ~agrees]
            .groupby(["library_language", "predicted_language"])
            .size()
            .reset_index(name="number of books")
            .rename(
                columns={
                    "library_language": "library language code",
                    "predicted_language": "predicted language code",
                }
            )
            .sort_values(
                ["number of books", "library language code", "predicted language code"],
                ascending=[False, True, True],
            )
        )
        outfile = data_dir / f"{model}_sami_disagreements.jsonl"
        disagreement_df.to_json(outfile, lines=True, orient="records", index=False)
        logger.info("Wrote %s", outfile)
