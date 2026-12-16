import logging
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
from tqdm import tqdm

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


if __name__ == "__main__":
    data_dir = Path("data/catalogue_languages_vs_detected_languages")
    top_n = 7
    max_langs = 5

    language_detection_models = ["gielladetect", "glotlid"]

    for model in language_detection_models:
        predicted_langs_file = data_dir / f"{model}_top_{top_n}_languages.jsonl"
        assert predicted_langs_file.exists(), "Run scripts in numbered order"

        predicted_df = pd.read_json(
            predicted_langs_file,
            lines=True,
            orient="records",
        )

        disagreement_counter = defaultdict(Counter)

        for i, row in tqdm(
            predicted_df.iterrows(),
            desc=f"Measuring disagreeing language pairs for model {model}",
            total=len(predicted_df),
        ):
            library_languages = set(row.library_languages)
            if len(library_languages) > max_langs:
                continue

            for agg_method in ["tokens", "paragraphs"]:
                num_langs = min(max_langs, len(library_languages))
                predicted_languages = set(
                    row[f"top_{top_n}_predicted_languages_{agg_method}"][:num_langs]
                )
                # Predicted languages that were not in library languages
                only_pred = tuple(sorted(predicted_languages - library_languages))

                # Library languages that were not predicted
                only_library = tuple(sorted(library_languages - predicted_languages))

                disagreement_counter[agg_method][(only_library, only_pred)] += 1

        for agg_method in ["tokens", "paragraphs"]:
            df = pd.DataFrame(
                [
                    {
                        "library lang codes": library_langs,
                        "predicted lang codes": predicted_langs,
                        "number of disagreements": count,
                    }
                    for (library_langs, predicted_langs), count in disagreement_counter[
                        agg_method
                    ].items()
                ]
            ).sort_values("number of disagreements", ascending=False)
            df.to_json(
                data_dir / f"{model}_disagreeing_languages_{agg_method}.jsonl",
                lines=True,
                orient="records",
                index=False,
            )
            logger.info(
                "Wrote %s", data_dir / f"{model}_disagreeing_languages_{agg_method}.jsonl"
            )
