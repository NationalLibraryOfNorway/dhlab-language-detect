import itertools
import logging
from collections import Counter
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from dhlab_language_detect.colors import categorical_colors, other_color, rgba
from dhlab_language_detect.disagreement import count_disagreeing_pairs
from dhlab_language_detect.interactive import figure_with_dropdown

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def make_sankey(pair_counter: Counter, num_pairs: int) -> go.Sankey:
    top_pairs = pair_counter.most_common(num_pairs)
    library_codes = sorted({library_lang for (library_lang, _), _ in top_pairs})
    predicted_codes = sorted({predicted_lang for (_, predicted_lang), _ in top_pairs})
    return go.Sankey(
        node={
            "label": library_codes + predicted_codes,
            "color": [rgba(categorical_colors[0], 0.6)] * len(library_codes)
            + [rgba(categorical_colors[1], 0.6)] * len(predicted_codes),
            "pad": 12,
        },
        link={
            # Library codes are the first nodes, predicted codes come after them
            "source": [library_codes.index(lib) for (lib, _), _ in top_pairs],
            "target": [
                len(library_codes) + predicted_codes.index(pred)
                for (_, pred), _ in top_pairs
            ],
            "value": [weight for _, weight in top_pairs],
            "color": rgba(other_color, 0.5),
        },
    )


if __name__ == "__main__":
    data_dir = Path("data/catalogue_languages_vs_detected_languages")
    figures_dir = Path("data/figures/disagreeing_languages/")
    figures_dir.mkdir(exist_ok=True, parents=True)
    num_pairs = 25

    language_detection_models = ["gielladetect", "glotlid"]

    file_suffixes = ["", "_without_special_codes"]
    sankeys = {}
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

        pair_counter, _ = count_disagreeing_pairs(disagreement_df)
        variant = f"{model}, {agg_method}" + (
            ", without special codes" if suffix else ""
        )
        sankeys[variant] = make_sankey(pair_counter, num_pairs)
        titles[variant] = (
            f"{model}: top {num_pairs} disagreements<br>"
            "left: library code, right: predicted code"
        )

    fig = figure_with_dropdown(sankeys, titles)
    fig.update_layout(width=900, height=750)
    sankey_file = figures_dir / "disagreeing_languages_sankey.html"
    fig.write_html(sankey_file)
    logger.info("Wrote %s", sankey_file)
