import logging
from pathlib import Path

import pandas as pd

from dhlab_language_detect.language_codes import describe_language_code

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# Valid ISO 639-3 codes that are probably typos in the library metadata,
# e.g. "nbo" (Nkukoli) for "nob"
suspected_typo_codes = ["nbo", "sve", "cro", "lag", "tan", "nen"]

# Guesses from the titles, authors and other language codes of the books
possibly_meant = {
    "nbo": "nob",
    "sve": "swe",
    "cro": "hrv",
    # "nen" is Nengone (New Caledonia), but the 1 book with this code is about
    #  Nenets women, and the ISO 639-3 code for Nenets is "yrk"
    "nen": "yrk",
    "lag": None,
    "tan": None,
}


if __name__ == "__main__":
    metadata_file = Path("data/library_metadata.jsonl")
    output_dir = Path("data/catalogue_languages_vs_detected_languages/")

    assert metadata_file.exists(), (
        f"{metadata_file} does not exist, run the scripts in order of number prefixes"
    )

    df = pd.read_json(metadata_file, lines=True, orient="records")
    df = df[~df.library_languages.isna()]

    df["suspected typo code"] = df.library_languages.apply(
        lambda languages: [code for code in suspected_typo_codes if code in languages]
    )
    df = df[df["suspected typo code"].apply(len) > 0]
    df = df.explode("suspected typo code")
    df["language name"] = df["suspected typo code"].apply(
        lambda code: describe_language_code(code, library_code=True)["language name"]
    )
    df["possibly meant"] = df["suspected typo code"].map(possibly_meant)
    df = df[
        [
            "suspected typo code",
            "language name",
            "possibly meant",
            "dhlabid",
            "title",
            "year",
            "names",
            "library_languages",
        ]
    ].sort_values(["suspected typo code", "dhlabid"])

    outfile = output_dir / "suspected_typos.jsonl"
    df.to_json(outfile, orient="records", lines=True, force_ascii=False)
    logger.info("Wrote %d books to %s", len(df), outfile)
