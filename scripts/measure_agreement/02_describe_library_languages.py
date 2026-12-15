import logging
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


if __name__ == "__main__":
    metadata_file = Path("data/library_metadata.jsonl")

    output_dir = Path("data/catalogue_languages_vs_detected_languages/")
    output_dir.mkdir(exist_ok=True)

    if not metadata_file.exists():
        logger.error(
            "%s does not exist, run the scripts in order of number prefixes",
            metadata_file,
        )
        sys.exit(1)

    df = pd.read_json(
        metadata_file,
        lines=True,
        orient="records",
    )

    liblangs_nan = df[df.library_languages.isna()]
    logger.info(
        "%d of %d books have no metadata (dropping)", len(liblangs_nan), len(df)
    )
    # Filter out rows with no metadata
    df = df[~df.library_languages.isna()]

    lens = df.library_languages.apply(len)
    c = Counter(lens)
    lens_df = pd.DataFrame(
        [
            {
                "number of languages": num_langs,
                "number of books with this many languages": num_books,
            }
            for num_langs, num_books in c.items()
        ]
    )
    lens_df.to_json(
        output_dir / "num_languages.jsonl", orient="records", index=False, lines=True
    )
    logger.info("Wrote %s", output_dir / "num_languages.jsonl")

    all_langs = [lang for lang_list in df.library_languages for lang in set(lang_list)]
    c = Counter(all_langs)
    langs_df = pd.DataFrame(
        [
            {
                "language": language,
                "number of books with this language tag": num_books,
                "percentage of total": round(num_books / len(df) * 100, 3),
            }
            for language, num_books in c.items()
        ]
    ).sort_values("percentage of total", ascending=False)

    langs_df.to_json(
        output_dir / "language_codes_freqs.jsonl",
        orient="records",
        index=False,
        lines=True,
    )
    logger.info("Wrote %s", output_dir / "language_codes_freqs.jsonl")
