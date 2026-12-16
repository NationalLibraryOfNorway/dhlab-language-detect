from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from dhlab_language_detect.colors import categorical_colors, other_color, rgba
from dhlab_language_detect.interactive import figure_with_dropdown
from dhlab_language_detect.models import language_detection_models


def make_sankey(top_pairs_df: pd.DataFrame) -> go.Sankey:
    library_codes = sorted(set(top_pairs_df["library language code"]))
    predicted_codes = sorted(set(top_pairs_df["predicted language code"]))
    return go.Sankey(
        node={
            "label": library_codes + predicted_codes,
            "color": [rgba(categorical_colors[0], 0.6)] * len(library_codes)
            + [rgba(categorical_colors[1], 0.6)] * len(predicted_codes),
            "pad": 12,
        },
        link={
            # Library codes are the first nodes, predicted codes come after them
            "source": [
                library_codes.index(lib)
                for lib in top_pairs_df["library language code"]
            ],
            "target": [
                len(library_codes) + predicted_codes.index(pred)
                for pred in top_pairs_df["predicted language code"]
            ],
            "value": top_pairs_df["number of books"],
            "color": rgba(other_color, 0.5),
        },
    )


if __name__ == "__main__":
    data_dir = Path("data/catalogue_languages_vs_detected_languages")
    num_pairs = 25

    sankeys = {}
    titles = {}
    for model in language_detection_models:
        disagreement_file = data_dir / f"{model}_sami_disagreements.jsonl"
        assert disagreement_file.exists(), (
            f"{disagreement_file} does not exist, run the scripts in order of number prefixes"
        )
        disagreement_df = pd.read_json(disagreement_file, lines=True, orient="records")

        sankeys[model] = make_sankey(disagreement_df.head(num_pairs))
        titles[model] = (
            f"{model}: top {num_pairs} disagreements involving Sámi<br>"
            "left: library code, right: predicted code"
        )

    fig = figure_with_dropdown(sankeys, titles)
    fig.update_layout(width=900, height=750)
    fig.show()
