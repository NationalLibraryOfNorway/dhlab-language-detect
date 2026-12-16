from collections import Counter

import pandas as pd


def count_disagreeing_pairs(disagreement_df: pd.DataFrame) -> tuple[Counter, int]:
    pair_counter = Counter()
    unpaired_count = 0

    for _, row in disagreement_df.iterrows():
        library_langs = row["library lang codes"]
        predicted_langs = row["predicted lang codes"]
        count = row["number of disagreements"]

        if not library_langs or not predicted_langs:
            # Both empty means library and model agree; only one empty can not be paired
            if library_langs or predicted_langs:
                unpaired_count += count
            continue

        # Each library lang counts 1/l and each predicted lang 1/m
        weight = count / (len(library_langs) * len(predicted_langs))
        for library_lang in library_langs:
            for predicted_lang in predicted_langs:
                pair_counter[(library_lang, predicted_lang)] += weight

    return pair_counter, unpaired_count
