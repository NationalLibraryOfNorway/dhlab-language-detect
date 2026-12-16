import itertools
import json
import logging
import sys
from argparse import ArgumentParser
from pathlib import Path

import fasttext
import matplotlib.pyplot as plt
import pandas as pd
from gielladetect.text_cat import Classifier
from matplotlib_venn import venn3
from matplotlib_venn.layout.venn3 import DefaultLayoutAlgorithm

from dhlab_language_detect.colors import categorical_colors, pastel_alpha
from dhlab_language_detect.language_codes import describe_language_code

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def glotlid_labels(model_file: str) -> set[str]:
    model = fasttext.load_model(model_file)
    # "__label__eng_Latn" -> "eng", like in scripts/01_detect.py
    return {
        label.replace("__label__", "").split("_")[0] for label in model.get_labels()
    }


def library_labels(language_codes_file: Path) -> set[str]:
    df = pd.read_json(language_codes_file, lines=True, orient="records")
    return set(df.language)


def venn_regions(sources: dict[str, set[str]]) -> list[tuple[str, set[str]]]:
    regions = []
    for num_sources in [3, 2, 1]:
        for included in itertools.combinations(sources, num_sources):
            excluded = [name for name in sources if name not in included]
            codes = set.intersection(*(sources[name] for name in included))
            codes -= set().union(*(sources[name] for name in excluded))
            if num_sources == 1:
                description = f"only in {included[0]}"
            else:
                description = f"in {' and '.join(included)}"
                if excluded:
                    description += f", not in {excluded[0]}"
            regions.append((description, codes))
    return regions


def plot_venn(ax: plt.Axes, sources: dict[str, set[str]], title: str) -> None:
    # Equal circle sizes, since glotlid has far more codes than the other sources
    venn3(
        subsets=tuple(sources.values()),
        set_labels=[f"{name}\n({len(codes)})" for name, codes in sources.items()],
        set_colors=categorical_colors[:3],
        alpha=pastel_alpha,
        ax=ax,
        layout_algorithm=DefaultLayoutAlgorithm(fixed_subset_sizes=(1,) * 7),
    )
    ax.set_title(title)


if __name__ == "__main__":
    parser = ArgumentParser(
        description="Sammenlign språkkodene til glotlid, gielladetect og bibliotekets metadata"
    )
    parser.add_argument(
        "--model_path", type=Path, default=None, help="Sti til lokal Glotlid-fil"
    )
    args = parser.parse_args()

    output_dir = Path("data/catalogue_languages_vs_detected_languages/")
    language_codes_file = output_dir / "language_codes_freqs.jsonl"

    if not language_codes_file.exists():
        logger.error(
            "%s does not exist, run the scripts in order of number prefixes",
            language_codes_file,
        )
        sys.exit(1)

    if args.model_path:
        model_file = str(args.model_path)
    else:
        from huggingface_hub import hf_hub_download

        model_file = hf_hub_download(repo_id="cis-lmu/glotlid", filename="model_v3.bin")

    sources = {
        "glotlid": glotlid_labels(model_file),
        "gielladetect": set(Classifier().langs),
        "library metadata": library_labels(language_codes_file),
    }
    mapped_sources = {
        "glotlid": {
            describe_language_code(code)["ISO 639-3 code"]
            for code in sources["glotlid"]
        },
        "gielladetect": {
            describe_language_code(code)["ISO 639-3 code"]
            for code in sources["gielladetect"]
        },
        "library metadata": {
            describe_language_code(code, library_code=True)["ISO 639-3 code"]
            for code in sources["library metadata"]
        },
    }

    codes_file = output_dir / "language_label_sources_venn_codes.json"
    with codes_file.open("w") as f:
        json.dump(
            {
                title: {
                    description: sorted(codes)
                    for description, codes in venn_regions(venn_sources)
                    # too many codes to be useful
                    if description != "only in glotlid"
                }
                for title, venn_sources in [
                    ("before mapping to ISO 639-3", sources),
                    ("after mapping to ISO 639-3", mapped_sources),
                ]
            },
            f,
            indent=2,
        )
    logger.info("Wrote %s", codes_file)

    # constrained layout makes room for the suptitle
    fig, (ax_before, ax_after) = plt.subplots(
        1, 2, figsize=(12, 6), layout="constrained"
    )
    plot_venn(ax_before, sources, "Before mapping to ISO 639-3")
    plot_venn(ax_after, mapped_sources, "After mapping to ISO 639-3")
    fig.suptitle("Language codes in glotlid, gielladetect and the library metadata")

    figures_dir = Path("data/figures/")
    figures_dir.mkdir(exist_ok=True)
    outfile = figures_dir / "language_label_sources_venn.png"
    fig.savefig(outfile)
    logger.info("Wrote %s", outfile)
