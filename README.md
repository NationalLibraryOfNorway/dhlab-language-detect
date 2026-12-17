
# Språkdeteksjon og analyse av språk på avsnittsnivå i DH-lab-databaser

Dette repoet inneholder skript for å kjøre språkdeteksjon på alle avsnitt i DH-labens databaser og analysere resultatet av dette.
I analysen tar vi utgangspunkt i samiske språk.

## Oppsett
Vi bruker python og pdm. 
Innstaller avhengigheter med `pdm install` 

## Kodeoversikt
Skriptene ligger i `scripts/`, og gjenbrukte funksjoner ligger i pakken `src/dhlab_language_detect/`.
Skriptene er nummerert etter kjørerekkefølge: et skript som bruker utdata fra et annet skript har et høyere nummer enn det. Skript med samme nummer er uavhengige av hverandre.
Kjør alle skriptene fra rota av repoet, f.eks. `pdm run scripts/02_language_statistics_per_text.py`. Stiene til data er relative til rota (`data/`).

# Språkdeteksjon
Bruk `scripts/01_detect.py` for å detektere språket i hvert avsnitt i en databasefil fra dhlab.
Vi bruker både gielladetect og glotlid.

Kjør skriptet i parallell, ved å bruke GNU parallel:

```bash
ls /data/db/ft/alto_1* | parallel -j4 "pdm run scripts/01_detect.py {} data/db_langs"
```

Du kan laste ned HF-modellen for glotlid separat fra skriptkjøring slik (for Docker):
```bash
mkdir models
pdm run hf download cis-lmu/glotlid model_v3.bin --local-dir ./models
```

# Analyse

## Språkstatistikk per tekst
Skriptet `scripts/02_language_statistics_per_text.py` lager språkstatistikk per bok for hver modell, for avsnitt på mellom 10 og 600 tokens. Bare bøker der modellen har detektert minst ett avsnitt på et av de samiske språkene i modellens vokabular (`model_sami_language_codes` i `src/dhlab_language_detect/language_codes.py`) er med. Utfilene er `data/language_statistics_gielladetect.jsonl` og `data/language_statistics_glotlid.jsonl`.

## Leveranse til UiT
Skriptene og notebookene som ble brukt til å lage leveransen i [data/sámi_language_statistics/](data/sámi_language_statistics) ligger i [scripts/delivery_to_uit/](scripts/delivery_to_uit), med egen README.

## Bibliotekets språkmetadata vs. detekterte språk
Skriptene i `scripts/03_catalogue_languages_vs_detected_languages/` sammenligner språkkodene i bibliotekets metadata med språkene som er detektert av modellene. De har sin egen nummerering, men forutsetter at `scripts/02_language_statistics_per_text.py` har kjørt.

Bibliotekets metadata og modellene bruker forskjellige kodesystemer (f.eks. `ger` i metadata og `deu` fra modellene). Derfor mappes alle språkkoder til ISO 639-3 med `describe_language_code` i `src/dhlab_language_detect/language_codes.py` før de sammenlignes.

- `01_get_library_metadata.py` henter metadata (inkludert språkkoder) fra Nettbibliotekets API for alle bøkene i utdataene fra `scripts/01_detect.py` (`data/db_langs/*.csv`), og skriver til `data/library_metadata.jsonl`.
- `02_describe_library_languages.py` teller hvor mange språkkoder bøkene har og hvor ofte hver språkkode forekommer. Skriver `num_languages.jsonl` og `language_codes_freqs.jsonl`, logger en oppsummering av kodetyper og scope (f.eks. hvilke koder som er makrospråk eller spesialkoder som `mul` og `und`), og lager et kakediagram av de vanligste språkkodene.
- `02b_suspected_library_language_code_typos.py` lister bøker med språkkoder som trolig er skrivefeil (f.eks. `nbo` for `nob`), og skriver `suspected_typos.jsonl`.
- `03_label_venn_diagram.py` sammenligner hvilke språkkoder som finnes i glotlid-modellen, gielladetect-modellen og bibliotekets metadata, i et Venn-diagram før og etter mapping til ISO 639-3. Skriver kodene i hver del av diagrammet (unntatt de som bare finnes i glotlid) til `language_label_sources_venn_codes.json`.
- `04_use_marc_to_find_translated_books_langcode.py` er foreløpig tomt.
- `05_filter_library_metadata.py` beholder bare bøker med én språkkode (etter mapping til ISO 639-3), og skriver til `data/library_metadata_single_language.jsonl`.
- `06_compare_library_and_predicted_languages.py` sammenligner bibliotekets språkkode med majoritetsspråket fra modellene, for bøkene i `data/library_metadata_single_language.jsonl` fra `05_*`. Majoritetsspråket er språket med størst andel i `language_statistics_tokens`. Skriver `{modell}_scores.json` (accuracy, og precision, recall og F1 for hvert samisk språk) og `{modell}_sami_disagreements.jsonl` (antall bøker per par av språkkode og majoritetsspråk som er ulike, bare for bøker der språkkoden eller majoritetsspråket er samisk).
- `07_visualize_disagreement.py` viser i et Sankey-diagram de vanligste uenighetene der bibliotekets språkkode eller majoritetsspråket er samisk. Figuren er interaktiv og åpnes i nettleseren (ingen fil skrives); velg modell i nedtrekksmenyen.

Utfilene fra `02_*`, `02b_*`, `03_*` og `06_*` skrives til [data/catalogue_languages_vs_detected_languages/](data/catalogue_languages_vs_detected_languages), og figurene (kakediagram og Venn-diagram) til [data/figures/](data/figures).
