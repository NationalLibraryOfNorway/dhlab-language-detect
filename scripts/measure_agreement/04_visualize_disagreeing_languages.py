import logging
from collections import Counter
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from dhlab_language_detect.colors import categorical_colors, pastel_alpha

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def count_disagreeing_pairs(disagreement_df: pd.DataFrame) -> tuple[Counter, int]:
    pair_counter = Counter()
    unpaired_count = 0

    for _, row in disagreement_df.iterrows():
        library_langs = row["library lang codes"]
        predicted_langs = row["predicted lang codes"]
        count = row["number of disagreements"]

        if not library_langs or not predicted_langs:
            # Both empty means library and model agree; only one empty can not be paired
            if library_langs or predicted_langs:
                unpaired_count += count
            continue

        # Each library lang counts 1/l and each predicted lang 1/m
        weight = count / (len(library_langs) * len(predicted_langs))
        for library_lang in library_langs:
            for predicted_lang in predicted_langs:
                pair_counter[(library_lang, predicted_lang)] += weight

    return pair_counter, unpaired_count


def plot_top_pairs(
    pair_counter: Counter, num_pairs: int, title: str, outfile: Path
) -> None:
    top_pairs = pair_counter.most_common(num_pairs)
    labels = [
        f"{library_lang} → {predicted_lang}"
        for (library_lang, predicted_lang), _ in top_pairs
    ]
    counts = [count for _, count in top_pairs]

    # Height grows with the number of bars so the labels don't overlap
    fig, ax = plt.subplots(figsize=(8, 0.3 * len(top_pairs) + 1.5))
    bars = ax.barh(labels, counts, color=categorical_colors[0], alpha=pastel_alpha)
    ax.invert_yaxis()  # most common pair at the top
    ax.bar_label(bars, fmt="%.0f")
    ax.margins(x=0.1)  # room for the bar labels
    # Keep only the x axis line
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(axis="y", length=0)

    # Title and the y label (horizontally above the chart), both centered over the bars
    ax.set_title(title, fontsize="x-large", pad=28)
    ax.text(
        0.5,
        1.01,
        "label from library metadata → predicted language",
        transform=ax.transAxes,
        ha="center",
        va="bottom",
        fontsize="large",
    )
    ax.set_xlabel("Number of books (weighted)")

    fig.tight_layout()
    fig.savefig(outfile)
    plt.close(fig)


if __name__ == "__main__":
    data_dir = Path("data/catalogue_languages_vs_detected_languages")
    figures_dir = Path("data/figures/")
    figures_dir.mkdir(exist_ok=True)
    num_pairs = 25

    language_detection_models = ["gielladetect", "glotlid"]

    for model in language_detection_models:
        for agg_method in ["tokens", "paragraphs"]:
            disagreement_file = data_dir / f"{model}_disagreeing_languages_{agg_method}.jsonl"
            assert disagreement_file.exists(), (
                f"{disagreement_file} does not exist, run the scripts in order of number prefixes"
            )
            disagreement_df = pd.read_json(disagreement_file, lines=True, orient="records")

            pair_counter, unpaired_count = count_disagreeing_pairs(disagreement_df)
            logger.info(
                "%s (%s): skipped %d books where only one of library/predicted languages was empty",
                model,
                agg_method,
                unpaired_count,
            )

            outfile = figures_dir / f"{model}_disagreeing_languages_{agg_method}.png"
            plot_top_pairs(
                pair_counter,
                num_pairs=num_pairs,
                title=f"Most common language pair disagreement for {model}",
                outfile=outfile,
            )
            logger.info("Wrote %s", outfile)
