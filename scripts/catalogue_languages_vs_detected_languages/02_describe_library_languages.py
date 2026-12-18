import logging
from collections import Counter
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from dhlab_language_detect.colors import (
    categorical_colors,
    other_color,
    pastel_alpha,
)
from dhlab_language_detect.language_codes import (
    describe_language_code,
    library_sami_language_codes,
)

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def plot_top_languages_pie(languages_df: pd.DataFrame, outfile: Path) -> None:
    num_books_column = "number of books with this language tag"
    num_top = 5
    top = languages_df.head(num_top)
    sizes = list(top[num_books_column]) + [
        languages_df[num_books_column][num_top:].sum()
    ]
    total = sum(sizes)
    names = [
        f"{describe_language_code(code, library_code=True)['language name'] or code}"
        f" ({code})"
        for code in top.language
    ] + [f"Other ({len(languages_df) - num_top} codes)"]
    labels = [f"{name}: {size / total:.1%}" for name, size in zip(names, sizes)]

    fig, ax = plt.subplots(figsize=(9, 5))
    wedges, _ = ax.pie(
        sizes,
        colors=categorical_colors[:num_top] + [other_color],
        wedgeprops={"alpha": pastel_alpha},
    )
    # Legend outside the pie, so it doesn't cover the slices
    ax.legend(wedges, labels, loc="center left", bbox_to_anchor=(1, 0.5), frameon=False)
    ax.set_title("Language codes in the library metadata")
    fig.tight_layout()
    fig.savefig(outfile)
    plt.close(fig)


def format_codes(languages_df: pd.DataFrame) -> str:
    num_books_column = "number of books with this language tag"
    return ", ".join(
        f"{row.language} ({row['language name']}, {row[num_books_column]} books)"
        for _, row in languages_df.fillna({"language name": "-"}).iterrows()
    )


def log_language_code_summary(languages_df: pd.DataFrame) -> None:
    num_books_column = "number of books with this language tag"
    descriptions = pd.DataFrame(
        [
            describe_language_code(code, library_code=True)
            for code in languages_df.language
        ],
        index=languages_df.index,
    )
    languages_df = languages_df.join(descriptions)
    logger.info("%d distinct language codes", len(languages_df))

    for column in ["code type", "scope"]:
        summary = languages_df.fillna({column: "none"}).groupby(column)
        for value, group in summary:
            logger.info(
                "%s %s: %d codes, %d language tags",
                column,
                value,
                len(group),
                group[num_books_column].sum(),
            )

    logger.info("Top 10 language codes: %s", format_codes(languages_df.head(10)))

    for scope in ["special", "macrolanguage"]:
        logger.info(
            "Codes with scope %s: %s",
            scope,
            format_codes(languages_df[languages_df.scope == scope]),
        )

    code_types = ["obsolete MARC", "retired ISO 639-3", "ISO 639-5", "not found"]
    for code_type in code_types:
        logger.info(
            "Codes of type %s: %s",
            code_type,
            format_codes(languages_df[languages_df["code type"] == code_type]),
        )

    changed = languages_df[languages_df.language != languages_df["ISO 639-3 code"]]
    logger.info(
        "%d codes (%d language tags) change when mapped to ISO 639-3",
        len(changed),
        changed[num_books_column].sum(),
    )


def log_sami_summary(df: pd.DataFrame) -> None:
    # Map to ISO 639-3 first, so the obsolete MARC code "lap" counts as "smi"
    iso_languages = df.library_languages.apply(
        lambda language_list: {
            describe_language_code(language, library_code=True)["ISO 639-3 code"]
            for language in language_list
        }
    )
    sami_languages = iso_languages.apply(
        lambda languages: languages & set(library_sami_language_codes)
    )
    has_sami = sami_languages.apply(len) > 0
    logger.info(
        "%d of %d books (%.3f%%) have at least one Sámi language code",
        has_sami.sum(),
        len(df),
        has_sami.mean() * 100,
    )

    raw_sami_codes = Counter(
        language
        for language_list in df.library_languages
        for language in set(language_list)
        if describe_language_code(language, library_code=True)["ISO 639-3 code"]
        in library_sami_language_codes
    )
    for code, num_books in raw_sami_codes.most_common():
        description = describe_language_code(code, library_code=True)
        logger.info(
            "Sámi code %s (%s, %s, ISO 639-3 %s): %d books",
            code,
            description["language name"],
            description["code type"],
            description["ISO 639-3 code"],
            num_books,
        )

    sami_iso_languages = iso_languages[has_sami]
    sami_only = sami_iso_languages.apply(
        lambda languages: languages <= set(library_sami_language_codes)
    )
    logger.info(
        "Of the books with a Sámi code: %d have only Sámi codes, %d also have other codes",
        sami_only.sum(),
        (~sami_only).sum(),
    )

    num_sami_per_book = Counter(sami_languages[has_sami].apply(len))
    for num_sami, num_books in sorted(num_sami_per_book.items()):
        logger.info("%d books have %d distinct Sámi codes", num_books, num_sami)

    sami_combinations = Counter(
        "+".join(sorted(languages))
        for languages in sami_languages[has_sami]
        if len(languages) > 1
    )
    logger.info(
        "Combinations of several Sámi codes in one book: %s",
        ", ".join(
            f"{combination} ({num_books} books)"
            for combination, num_books in sami_combinations.most_common()
        ),
    )

    other_languages = Counter(
        language
        for languages in sami_iso_languages
        for language in languages - set(library_sami_language_codes)
    )
    logger.info(
        "Top 10 non-Sámi codes in books with a Sámi code: %s",
        ", ".join(
            f"{code} ({num_books} books)"
            for code, num_books in other_languages.most_common(10)
        ),
    )


if __name__ == "__main__":
    metadata_file = Path("data/library_metadata.jsonl")

    output_dir = Path("data/catalogue_languages_vs_detected_languages/")
    output_dir.mkdir(exist_ok=True)
    figures_dir = Path("data/figures/")
    figures_dir.mkdir(exist_ok=True)

    assert metadata_file.exists(), (
        f"{metadata_file} does not exist, run the scripts in order of number prefixes"
    )

    df = pd.read_json(
        metadata_file,
        lines=True,
        orient="records",
    )

    liblangs_nan = df[df.library_languages.isna()]
    logger.info(
        "%d of %d books have no metadata (dropping)", len(liblangs_nan), len(df)
    )
    df = df[~df.library_languages.isna()]
    logger.info("Number of books after dropping: %d", len(df))
    lens = df.library_languages.apply(len)
    c = Counter(lens)
    lens_df = pd.DataFrame(
        [
            {
                "number of languages": num_languages,
                "number of books with this many languages": num_books,
            }
            for num_languages, num_books in c.items()
        ]
    )
    lens_df = lens_df.sort_values("number of languages")
    lens_df.to_json(
        output_dir / "num_languages.jsonl", orient="records", index=False, lines=True
    )
    logger.info("Wrote %s", output_dir / "num_languages.jsonl")

    all_languages = [
        language
        for language_list in df.library_languages
        for language in set(language_list)
    ]
    c = Counter(all_languages)
    languages_df = pd.DataFrame(
        [
            {
                "language": language,
                "number of books with this language tag": num_books,
                "percentage of total": round(num_books / len(df) * 100, 3),
            }
            for language, num_books in c.items()
        ]
    ).sort_values(
        ["number of books with this language tag", "language"],
        ascending=[False, True],
    )

    languages_df.to_json(
        output_dir / "language_codes_freqs.jsonl",
        orient="records",
        index=False,
        lines=True,
        force_ascii=False,
    )
    logger.info("Wrote %s", output_dir / "language_codes_freqs.jsonl")

    log_language_code_summary(languages_df)

    pie_file = figures_dir / "library_language_codes_pie.png"
    plot_top_languages_pie(languages_df, pie_file)
    logger.info("Wrote %s", pie_file)

    log_sami_summary(df)
