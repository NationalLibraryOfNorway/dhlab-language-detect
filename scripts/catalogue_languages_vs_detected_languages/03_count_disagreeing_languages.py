import itertools
import logging
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
from tqdm import tqdm

from dhlab_language_detect.language_codes import describe_language_code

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

        # One counter per file suffix: all codes, and without special codes
        file_suffixes = ["", "_without_special_codes"]
        disagreement_counter = {suffix: defaultdict(Counter) for suffix in file_suffixes}
        num_only_special_codes = 0

        for i, row in tqdm(
            predicted_df.iterrows(),
            desc=f"Measuring disagreeing language pairs for model {model}",
            total=len(predicted_df),
        ):
            for suffix in file_suffixes:
                library_languages = set(row.library_languages)
                # Special codes (mul, und, zxx and mis) are not languages
                if suffix == "_without_special_codes":
                    library_languages = {
                        lang
                        for lang in library_languages
                        if describe_language_code(lang)["scope"] != "special"
                    }
                    if not library_languages:
                        num_only_special_codes += 1
                        continue
                if len(library_languages) > max_langs:
                    continue

                for agg_method in ["tokens", "paragraphs"]:
                    num_langs = min(max_langs, len(library_languages))
                    ranked_predicted_languages = row[
                        f"top_{top_n}_predicted_languages_{agg_method}"
                    ]
                    if suffix == "_without_special_codes":
                        ranked_predicted_languages = [
                            lang
                            for lang in ranked_predicted_languages
                            if describe_language_code(lang)["scope"] != "special"
                        ]
                    predicted_languages = set(ranked_predicted_languages[:num_langs])
                    # Predicted languages that were not in library languages
                    only_pred = tuple(sorted(predicted_languages - library_languages))

                    # Library languages that were not predicted
                    only_library = tuple(
                        sorted(library_languages - predicted_languages)
                    )

                    disagreement_counter[suffix][agg_method][
                        (only_library, only_pred)
                    ] += 1

        logger.info(
            "%s: %d books only have special library codes, left out without special codes",
            model,
            num_only_special_codes,
        )

        for suffix, agg_method in itertools.product(
            file_suffixes, ["tokens", "paragraphs"]
        ):
            df = pd.DataFrame(
                [
                    {
                        "library lang codes": library_langs,
                        "predicted lang codes": predicted_langs,
                        "number of disagreements": count,
                    }
                    for (library_langs, predicted_langs), count in disagreement_counter[
                        suffix
                    ][agg_method].items()
                ]
            ).sort_values("number of disagreements", ascending=False)
            outfile = data_dir / f"{model}_disagreeing_languages_{agg_method}{suffix}.jsonl"
            df.to_json(
                outfile,
                lines=True,
                orient="records",
                index=False,
            )
            logger.info("Wrote %s", outfile)
