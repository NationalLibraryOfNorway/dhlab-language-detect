import logging
from pathlib import Path

import pandas as pd

from dhlab_language_detect.language_codes import describe_language_code

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


if __name__ == "__main__":
    # Switch to the output of 04 when it has one
    metadata_file = Path("data/library_metadata.jsonl")
    output_file = Path("data/library_metadata_single_language.jsonl")

    assert metadata_file.exists(), (
        f"{metadata_file} does not exist, run the scripts in order of number prefixes"
    )

    df = pd.read_json(metadata_file, lines=True, orient="records")
    logger.info("%d books in %s", len(df), metadata_file)

    num_books = len(df)
    df = df[
        df.library_languages.apply(
            lambda languages: isinstance(languages, list) and len(languages) > 0
        )
    ]
    logger.info("Dropped %d books without library language codes", num_books - len(df))

    mapped_library_languages = df.library_languages.apply(
        lambda languages: sorted(
            {
                describe_language_code(language, library_code=True)["ISO 639-3 code"]
                for language in languages
            }
        )
    )

    num_books = len(df)
    df = df[mapped_library_languages.apply(len) == 1].copy()
    logger.info(
        "Dropped %d books with more than one library language code",
        num_books - len(df),
    )
    df["library language code"] = mapped_library_languages.str[0]

    logger.info("%d single-language books left", len(df))

    df.to_json(output_file, lines=True, orient="records", index=False)
    logger.info("Wrote %s", output_file)
