# Language code groups

`describe_language_code` in `src/dhlab_language_detect/language_codes.py` gives each code a `code type`, a `scope` and an `ISO 639-3 code`. `02_describe_library_languages.py` groups the library codes by `code type` and `scope`.

## Code type

| code type | Meaning | Example |
|---|---|---|
| `ISO 639-3` | Valid, active ISO 639-3 code | `sme`, `nob` |
| `ISO 639-2B` | MARC/bibliographic code | `ger` → `deu` |
| `ISO 639-2T` | Terminology code, mostly the same as ISO 639-3 | |
| `ISO 639-1` | Two-letter code | `nb` → `nob` |
| `retired ISO 639-3` | ISO 639-3 code that is no longer active, mapped to its replacement if it has one | |
| `obsolete MARC` | Discontinued MARC code (`obsolete_marc_codes`), only for library codes | `lap` → `smi` |
| `ISO 639-5` | Language family or group | `smi`, `gem` |
| `language name` | Matched on a language name, not a code | |
| `not found` | Not in any code list | |

A code with a variant suffix (e.g. `rmy-rka`) is described by its base code, with "with variant" added to the code type.

## Scope

| scope | Meaning |
|---|---|
| `individual` | A single language |
| `macrolanguage` | Umbrella code, e.g. `nor` for `nob` and `nno` |
| `special` | `mul`, `und`, `zxx`, `mis`: not languages |
| `collective` | ISO 639-5 group codes |
| none | `not found` codes |
