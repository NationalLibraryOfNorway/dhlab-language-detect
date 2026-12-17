import logging
from collections import defaultdict
from pathlib import Path

from dhlab_language_detect.label_sources import (
    books_with_sami_label,
    label_columns,
    label_sources,
    metadata_columns,
)

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def weighted_vote(
    labels: dict[str, str | None], weights: dict[str, float]
) -> str | None:
    # Missing labels don't vote. A tie for the most votes gives no silver label
    votes = defaultdict(float)
    for source, label in labels.items():
        if isinstance(label, str):
            votes[label] += weights[source]
    if not votes:
        return None
    most_votes = max(votes.values())
    winners = [label for label, vote in votes.items() if vote == most_votes]
    return winners[0] if len(winners) == 1 else None


if __name__ == "__main__":
    metadata_file = Path("data/library_metadata_single_language.jsonl")
    output_dir = Path("data/ensemble_for_language_identification_eval")
    output_dir.mkdir(exist_ok=True)
    output_file = output_dir / "silver_labels.jsonl"
    library_weight = 1.25
    model_weight = 1.0

    weights = {
        source: library_weight if source == "library" else model_weight
        for source in label_sources
    }

    df = books_with_sami_label(metadata_file)
    df["silver language code"] = df[label_columns].apply(
        lambda row: weighted_vote(dict(zip(label_sources, row)), weights), axis=1
    )
    logger.info(
        "%d books without a silver label (tie)", df["silver language code"].isna().sum()
    )

    df[metadata_columns + label_columns + ["silver language code"]].to_json(
        output_file, lines=True, orient="records", index=False
    )
    logger.info("Wrote %s", output_file)
