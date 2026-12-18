import concurrent.futures
from contextlib import ExitStack
from pathlib import Path
from typing import TextIO

import pandas as pd
from tqdm import tqdm

from dhlab_language_detect.language_codes import describe_language_code
from dhlab_language_detect.models import language_detection_models


# Only the most frequent languages per book are kept, to keep the output files small
num_top_languages = 5


def top_language_shares(
    per_language: pd.DataFrame, lang_column: str, share_column: str
) -> pd.Series:
    """Make a {langcode: share} dict per text with the largest shares"""
    top = (
        per_language.sort_values(
            ["dhlabid", share_column, lang_column], ascending=[True, False, True]
        )
        .groupby("dhlabid")
        .head(num_top_languages)
    )
    return top.groupby("dhlabid")[[lang_column, share_column]].apply(
        lambda df_: dict(zip(df_[lang_column], df_[share_column]))
    )


def statistics_per_text(df: pd.DataFrame, lang_column: str) -> pd.DataFrame:
    """Make one row of language statistics per text, using the given lang column"""
    per_text = df.groupby("dhlabid").tokens_para_text.agg(
        num_tokens="sum", num_paragraphs="size"
    )
    per_language = (
        df.groupby(["dhlabid", lang_column], observed=True)
        .tokens_para_text.agg(tokens="sum", paragraphs="size")
        .reset_index()
        .join(per_text, on="dhlabid")
    )
    # Shares of all tokens and paragraphs in the text (after filter), so the
    # top languages' shares can sum to less than 1
    per_language["tokens_share"] = per_language.tokens / per_language.num_tokens
    per_language["paragraphs_share"] = (
        per_language.paragraphs / per_language.num_paragraphs
    )

    per_text["language_statistics_tokens"] = top_language_shares(
        per_language, lang_column, "tokens_share"
    )
    per_text["language_statistics_paragraphs"] = top_language_shares(
        per_language, lang_column, "paragraphs_share"
    )
    return per_text.reset_index()


def count_detected_languages(
    csv_file: Path, models: list[str]
) -> dict[str, pd.DataFrame]:
    """Read the csv once and return the statistics dataframe for each model"""
    lang_columns = [f"{model}_lang" for model in models]
    df = pd.read_csv(
        csv_file,
        usecols=["dhlabid", "tokens_para_text", *lang_columns],
        dtype={lang_column: "category" for lang_column in lang_columns},
    )

    # filter out too short and too long paragraphs (see scripts/delivery_to_uit/notebooks/plot_agreement.ipynb)
    df = df[(df.tokens_para_text >= 10) & (df.tokens_para_text <= 600)].copy()

    # Codes that map to the same ISO 639-3 code (e.g. variants like "rmy-rka") are
    # counted as one language. Mapped once per distinct code, since they are categories
    for lang_column in lang_columns:
        iso_codes = {
            code: describe_language_code(code)["ISO 639-3 code"]
            for code in df[lang_column].cat.categories
        }
        df[lang_column] = df[lang_column].map(iso_codes).astype("category")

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
