import logging
from collections import Counter
from pathlib import Path

from dhlab_language_detect.label_sources import (
    books_with_sami_label,
    label_columns,
    label_sources,
    metadata_columns,
)

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

cases = ["all agree", "all but one agree", "none agree", "other"]


def ensemble_case(labels: dict[str, str | None]) -> tuple[str, str | None]:
    # Missing labels never agree with any other label
    counts = Counter(label for label in labels.values() if isinstance(label, str))
    if not counts:
        return "none agree", None
    majority_label, num_agreeing = counts.most_common(1)[0]
    if num_agreeing == len(labels):
        return "all agree", None
    if num_agreeing == 1:
        return "none agree", None
    if num_agreeing == len(labels) - 1:
        odd_source = next(
            source for source, label in labels.items() if label != majority_label
        )
        return "all but one agree", odd_source
    return "other", None


if __name__ == "__main__":
    metadata_file = Path("data/library_metadata_single_language.jsonl")
    output_dir = Path("data/ensemble_for_language_identification_eval")
    output_dir.mkdir(exist_ok=True)

    df = books_with_sami_label(metadata_file)

    case_and_odd_source = df[label_columns].apply(
        lambda row: ensemble_case(dict(zip(label_sources, row))), axis=1
    )
    df["case"] = case_and_odd_source.str[0]
    df["odd label source"] = case_and_odd_source.str[1]

    for case in cases:
        logger.info("%s: %d books", case, (df.case == case).sum())
    for source in label_sources:
        logger.info(
            "all but one agree, %s is the odd one out: %d books",
            source,
            (df["odd label source"] == source).sum(),
        )

    labels_file = output_dir / "labels.jsonl"
    df[["dhlabid", "urn", "title", *label_columns, "case", "odd label source"]].to_json(
        labels_file, lines=True, orient="records", index=False
    )
    logger.info("Wrote %s", labels_file)

    none_agree_file = output_dir / "none_agree.jsonl"
    df[df.case == "none agree"][metadata_columns + label_columns].to_json(
        none_agree_file, lines=True, orient="records", index=False
    )
    logger.info("Wrote %s", none_agree_file)

    # One row per case and combination of labels, e.g. how often all models say
    # "sme" while the library says "smi"
    counts_df = (
        df.groupby(["case", "odd label source", *label_columns], dropna=False)
        .size()
        .reset_index(name="number of books")
    )
    counts_df["case order"] = counts_df.case.map(cases.index)
    counts_df = counts_df.sort_values(
        ["case order", "odd label source", "number of books"],
        ascending=[True, True, False],
    ).drop(columns="case order")
    counts_file = output_dir / "case_counts.jsonl"
    counts_df.to_json(counts_file, lines=True, orient="records", index=False)
    logger.info("Wrote %s", counts_file)
