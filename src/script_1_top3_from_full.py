#script_1_top3_from_full.py

import os
import pandas as pd

# Adjust if your CSV is elsewhere
IN_CSV = os.path.join("output_tn", "tn_roundwise_results.csv")
OUT_CSV = os.path.join("output_tn", "tn_roundwise_results_top3.csv")


def main():
    df = pd.read_csv(IN_CSV)

    # Ensure numeric
    df["round_no"] = pd.to_numeric(df["round_no"], errors="coerce")
    df["votes_total"] = pd.to_numeric(df["votes_total"], errors="coerce").fillna(0)

    # Identify final round per candidate in each constituency
    last_round = (
        df.sort_values("round_no")
          .groupby(
              ["constituency_code", "candidate", "party",
               "constituency_no", "constituency_name"],
              as_index=False
          )
          .tail(1)[
              ["constituency_code", "candidate", "party",
               "constituency_no", "constituency_name", "votes_total"]
          ]
    )

    last_round = last_round.sort_values(
        ["constituency_code", "votes_total"], ascending=[True, False]
    )
    last_round["rank"] = last_round.groupby("constituency_code")["votes_total"].rank(method="first", ascending=False)

    top3 = last_round[last_round["rank"] <= 3].copy()

    # Filter original df to only those top‑3 candidates
    key_cols = ["constituency_code", "candidate", "party"]
    top3_full = df.merge(top3[key_cols], on=key_cols, how="inner")

    top3_full.sort_values(
        ["constituency_no", "round_no", "candidate"], inplace=True
    )

    os.makedirs(os.path.dirname(OUT_CSV), exist_ok=True)
    top3_full.to_csv(OUT_CSV, index=False, encoding="utf-8")
    print("Written:", OUT_CSV, "rows:", len(top3_full))


if __name__ == "__main__":
    main()