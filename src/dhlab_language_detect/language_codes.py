import csv
import functools
from importlib.resources import files

from iso639 import Language, LanguageNotFoundError

# All Sámi languages in ISO 639-3, and the ISO 639-5 group code "smi". For library
# codes after mapping with describe_language_code(code, library_code=True), so the
# obsolete MARC code "lap" is included as "smi"
library_sami_language_codes = [
    "sme",
    "sma",
    "smj",
    "smi",
    "sms",
    "smn",
    "sju",
    "sje",
    "sjd",
    "sjt",
    "sjk",
    "sia",
]

# The Sámi languages in each model's vocabulary. Keys are the model names in
# language_detection_models (models.py)
# Sources: gielladetect Classifier().langs; glotlid model_v3.bin and model_v4.bin
# labels; heliport 1.0.1 confidenceThresholds file (one line per language)
model_sami_language_codes = {
    "gielladetect": ["sme", "sma", "smj", "sms", "smn"],
    "glotlid": ["sme", "sma", "smj", "sms", "smn", "sju"],
    "glotlid_v4": ["sme", "sma", "smj", "sms", "smn", "sju", "sjd"],
    "heliport": ["sme", "sma", "smj", "sms", "smn", "sju", "sjd", "sjk"],
}

# Discontinued MARC language codes that are still used in the library metadata.
# Only for library codes: some of them are also valid (but unrelated) ISO 639-3
# codes, e.g. "lap" is Laka (Chad) in ISO 639-3, which glotlid uses.
# Source: Library of Congress, MARC Code List for Languages (discontinued codes)
obsolete_marc_codes = {
    "lap": "smi",  # Sami
    "scr": "hrv",  # Serbo-Croatian (Roman)
    "tag": "tgl",  # Tagalog
}

# ISO 639-5 codes for language families and groups, with English names.
# Source: Library of Congress, ISO 639-5 registration authority,
# https://id.loc.gov/vocabulary/iso639-5.tsv (retrieved 2026-12-16)
with (files("dhlab_language_detect") / "iso639-5.tsv").open(encoding="utf-8") as f:
    iso639_5_codes = {
        row["code"]: row["Label (English)"] for row in csv.DictReader(f, delimiter="\t")
    }

scopes = {"I": "individual", "M": "macrolanguage", "S": "special"}


@functools.cache
def describe_language_code(
    code: str, library_code: bool = False
) -> dict[str, str | None]:
    # Variant suffixes, e.g. gielladetect's "rmy-rka", are described by the base code
    if "-" in code:
        base_code_description = describe_language_code(code.split("-")[0], library_code)
        return {
            **base_code_description,
            "code type": f"{base_code_description['code type']} with variant",
        }

    if library_code and code in obsolete_marc_codes:
        return {
            **describe_language_code(obsolete_marc_codes[code]),
            "code type": "obsolete MARC",
        }

    # ISO 639-5 codes are language families and groups, with no ISO 639-3 equivalent
    if code in iso639_5_codes:
        return {
            "code type": "ISO 639-5",
            "language name": iso639_5_codes[code],
            "scope": "collective",
            "ISO 639-3 code": code,
        }

    # No ISO 639-2B code is also a 639-3 code for another language, so the order
    # Language.match tries them in (639-3 first) is safe
    try:
        language = Language.match(code)
    except LanguageNotFoundError:
        return {
            "code type": "not found",
            "language name": None,
            "scope": None,
            "ISO 639-3 code": code,
        }
    if code == language.part3:
        code_type = "ISO 639-3" if language.status == "A" else "retired ISO 639-3"
    elif code == language.part2b:
        code_type = "ISO 639-2B"
    elif code == language.part2t:
        code_type = "ISO 639-2T"
    elif code == language.part1:
        code_type = "ISO 639-1"
    else:
        code_type = "language name"

    return {
        "code type": code_type,
        "language name": language.name,
        "scope": scopes.get(language.scope, language.scope),
        "ISO 639-3 code": language.retire_change_to or language.part3 or code,
    }
