import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_fscore_support

from dhlab_language_detect.label_sources import label_sources
from dhlab_language_detect.language_codes import (
    library_sami_language_codes,
    model_sami_language_codes,
)

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


if __name__ == "__main__":
    data_dir = Path("data/ensemble_for_language_identification_eval")
    silver_file = data_dir / "silver_labels.jsonl"

    assert silver_file.exists(), (
        f"{silver_file} does not exist, run the scripts in order of number prefixes"
    )

    df = pd.read_json(silver_file, lines=True, orient="records")
    num_books = len(df)
    df = df[df["silver language code"].notna()]
    logger.info("Dropped %d books without a silver label", num_books - len(df))

    for source in label_sources:
        # Books not in a model's statistics file have no label, which counts as wrong
        predicted = df[f"{source} language code"].fillna("missing")
        logger.info("%s: %d books without a label", source, (predicted == "missing").sum())
        agrees = predicted == df["silver language code"]
        # Scores only for the Sámi languages the source can give
        sami_language_codes = (
            library_sami_language_codes
            if source == "library"
            else model_sami_language_codes[source]
        )

        # nan (written as null) when a language is never in the silver data or never given
        precision, recall, f1, support = precision_recall_fscore_support(
            df["silver language code"],
            predicted,
            labels=sami_language_codes,
            average=None,
            zero_division=np.nan,
        )
        scores_file = data_dir / f"{source}_scores.json"
        with scores_file.open("w") as f:
            json.dump(
                {
                    "number of books": len(df),
                    "number of agreements": int(agrees.sum()),
                    "accuracy": agrees.mean(),
                    "sami languages": {
                        language: {
                            "precision": None if np.isnan(p) else p,
                            "recall": None if np.isnan(r) else r,
                            "f1": None if np.isnan(f) else f,
                            "number of books in silver data": int(n),
                            "number of books with this label": int(
                                (predicted == language).sum()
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
