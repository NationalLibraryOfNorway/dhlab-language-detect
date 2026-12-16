import itertools
import logging
from collections import Counter
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from dhlab_language_detect.colors import categorical_colors, pastel_alpha, rgba
from dhlab_language_detect.disagreement import count_disagreeing_pairs
from dhlab_language_detect.interactive import figure_with_dropdown

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def make_bar_chart(pair_counter: Counter, num_pairs: int) -> go.Bar:
    top_pairs = pair_counter.most_common(num_pairs)
    return go.Bar(
        x=[count for _, count in top_pairs],
        y=[
            f"{library_lang} → {predicted_lang}"
            for (library_lang, predicted_lang), _ in top_pairs
        ],
        orientation="h",
        text=[f"{count:.0f}" for _, count in top_pairs],
        textposition="outside",
        marker_color=rgba(categorical_colors[0], pastel_alpha),
    )


if __name__ == "__main__":
    data_dir = Path("data/catalogue_languages_vs_detected_languages")
    figures_dir = Path("data/figures/disagreeing_languages/")
    figures_dir.mkdir(exist_ok=True, parents=True)
    num_pairs = 25

    language_detection_models = ["gielladetect", "glotlid"]

    file_suffixes = ["", "_without_special_codes"]
    bar_charts = {}
    titles = {}
    for model, agg_method, suffix in itertools.product(
        language_detection_models, ["tokens", "paragraphs"], file_suffixes
    ):
        name = f"{model}_disagreeing_languages_{agg_method}{suffix}"
        disagreement_file = data_dir / f"{name}.jsonl"
        assert disagreement_file.exists(), (
            f"{disagreement_file} does not exist, run the scripts in order of number prefixes"
        )
        disagreement_df = pd.read_json(disagreement_file, lines=True, orient="records")

        pair_counter, unpaired_count = count_disagreeing_pairs(disagreement_df)
        logger.info(
            "%s: skipped %d books where only one of library/predicted languages was empty",
            name,
            unpaired_count,
        )

        variant = f"{model}, {agg_method}" + (
            ", without special codes" if suffix else ""
        )
        bar_charts[variant] = make_bar_chart(pair_counter, num_pairs)
        titles[variant] = (
            f"Most common language code disagreement for {model}<br>"
            "label from library metadata → predicted language code"
        )

    fig = figure_with_dropdown(bar_charts, titles)
    fig.update_layout(
        yaxis={"autorange": "reversed"},  # most common pair at the top
        xaxis_title="Disagreement occurrence per book",
        width=900,
        height=800,
    )
    bar_chart_file = figures_dir / "disagreeing_languages_bar_chart.html"
    fig.write_html(bar_chart_file)
    logger.info("Wrote %s", bar_chart_file)
