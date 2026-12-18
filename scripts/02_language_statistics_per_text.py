import concurrent.futures
from contextlib import ExitStack
from pathlib import Path
from typing import TextIO

import pandas as pd
from tqdm import tqdm

from dhlab_language_detect.models import language_detection_models


def language_percentages_tokens(df: pd.DataFrame, lang_column: str) -> dict[str, float]:
    """Make a dict of {langcode: % of tokens in this language} (after filter)"""
    total_freq = df.sum()["tokens_para_text"]
    languages = df.groupby(lang_column).sum()["tokens_para_text"] / total_freq
    return languages.to_dict()


def language_percentages_paragraphs(
    df: pd.DataFrame, lang_column: str
) -> dict[str, float]:
    """Make a dict of {langcode: % of paragraphs in this language} (after filter)"""

    total_paragraphs = len(df)
    languages = df.groupby(lang_column).count() / total_paragraphs
    return languages.to_dict()["dhlabid"]


def statistics_per_text(df: pd.DataFrame, lang_column: str) -> pd.DataFrame:
    """Make one row of language statistics per text, using the given lang column"""

    return pd.DataFrame(
        {
            "dhlabid": dhlabid,
            "num_tokens": df_.sum()["tokens_para_text"],
            "num_paragraphs": len(df_),
            "language_statistics_tokens": language_percentages_tokens(df_, lang_column),
            "language_statistics_paragraphs": language_percentages_paragraphs(
                df_, lang_column
            ),
        }
        for dhlabid, df_ in df.groupby("dhlabid")
    )


def count_detected_languages(
    csv_file: Path, models: list[str]
) -> dict[str, pd.DataFrame]:
    """Read the csv once and return the statistics dataframe for each model"""
    df = pd.read_csv(csv_file)

    # filter out too short and too long paragraphs (see scripts/delivery_to_uit/notebooks/plot_agreement.ipynb)
    df = df[(df.tokens_para_text >= 10) & (df.tokens_para_text <= 600)]

    # Books with no paragraphs left after the filter get no statistics
    return {model: statistics_per_text(df, f"{model}_lang") for model in models}


def write_jsonl(df: pd.DataFrame, f: TextIO):
    if df.empty:
        return
    f.write(df.to_json(orient="records", lines=True, force_ascii=False))
    f.flush()


def make_language_statistics_across_csvs(
    csvs: list[Path],
    max_workers: int,
    output_files: dict[str, Path],
):
    with (
        concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor,
        ExitStack() as stack,
    ):
        output_fs = {
            model: stack.enter_context(output_file.open("w", encoding="utf-8"))
            for model, output_file in output_files.items()
        }
        futures = [
            executor.submit(
                count_detected_languages,
                csv_file=csv_file,
                models=list(output_files),
            )
            for csv_file in csvs
        ]
        for future in tqdm(concurrent.futures.as_completed(futures), total=len(csvs)):
            for model, statistics_df in future.result().items():
                write_jsonl(statistics_df, output_fs[model])


if __name__ == "__main__":
    # juster avhengig av datamaskin
    max_workers = 8

    data_dir = Path("data")

    csvs = list((data_dir / "db_langs/").glob("*.csv"))

    make_language_statistics_across_csvs(
        csvs=csvs,
        max_workers=max_workers,
        output_files={
            model: data_dir / f"language_statistics_{model}.jsonl"
            for model in language_detection_models
        },
    )
