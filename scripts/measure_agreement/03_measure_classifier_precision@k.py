import json
import logging
from collections import defaultdict
from pathlib import Path

import pandas as pd
from tqdm import tqdm

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def normalized_precision_at_k(
    library_languages: set[str], langs: list[str], k: int
) -> float:
    """Calculate normalised precision @ k between library languages and predicted languages"""
    top_k_langs = set(langs[:k])

    # Do not punish classifier when there are fewer than k languages
    denominator = min(k, len(library_languages))

    return len(library_languages.intersection(top_k_langs)) / denominator


if __name__ == "__main__":
    ks = [1, 2, 3, 4]
    n = 7

    data_dir = Path("data/catalogue_languages_vs_detected_languages")
    columns_to_keep = (
        ["dhlabid"]
        + [f"prec_@_{k}_tokens" for k in ks]
        + [f"prec_@_{k}_paragraphs" for k in ks]
    )

    language_detection_models = ["gielladetect", "glotlid"]

    for model in language_detection_models:
        predicted_langs_file = data_dir / f"{model}_top_{n}_languages.jsonl"
        assert predicted_langs_file.exists(), (
            f"{predicted_langs_file} does not exist, run the scripts in order of number prefixes"
        )
        predicted_df = pd.read_json(
            predicted_langs_file,
            lines=True,
            orient="records",
        )

        tokens_scores = defaultdict(list)
        paragraphs_scores = defaultdict(list)

        for i, row in tqdm(
            predicted_df.iterrows(),
            desc=f"Measuring precision@k={ks} for each row in {model} predictions",
            total=len(predicted_df),
        ):
            library_languages = set(row.library_languages)
            for k in ks:
                prec_at_k_tokens = normalized_precision_at_k(
                    library_languages=library_languages,
                    langs=row[f"top_{n}_predicted_languages_tokens"],
                    k=k,
                )

                prec_at_k_paragraphs = normalized_precision_at_k(
                    library_languages=library_languages,
                    langs=row[f"top_{n}_predicted_languages_paragraphs"],
                    k=k,
                )
                tokens_scores[k].append(prec_at_k_tokens)
                paragraphs_scores[k].append(prec_at_k_paragraphs)

        for k in ks:
            predicted_df[f"prec_@_{k}_tokens"] = tokens_scores[k]
            predicted_df[f"prec_@_{k}_paragraphs"] = paragraphs_scores[k]

        outfile = data_dir / f"{model}_scores.jsonl"
        predicted_df[columns_to_keep].to_json(
            outfile, lines=True, orient="records", index=False
        )
        logger.info("Wrote scores per books for model %s to %s", model, outfile)

        aggregate_scores = {}
        for k in ks:
            aggregate_scores[f"prec_@_{k}_tokens_mean"] = predicted_df[
                f"prec_@_{k}_tokens"
            ].mean()
            aggregate_scores[f"prec_@_{k}_paragraphs_mean"] = predicted_df[
                f"prec_@_{k}_paragraphs"
            ].mean()

        outfile = data_dir / f"{model}_aggregate_scores.json"
        with outfile.open("w+") as f:
            f.write(
                json.dumps(aggregate_scores, indent=4),
            )
        logger.info("Wrote scores across books for model %s to %s", model, outfile)
