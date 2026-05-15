# script_3_ofinterest.py

import os
import pandas as pd
import plotly.express as px

IN_CSV = os.path.join("output_tn", "tn_roundwise_results_top3.csv")
OUT_CSV = os.path.join("output_tn", "tn_roundwise_results_ofinterest.csv")
CHART_DIR = os.path.join("output_tn", "tn_charts_ofinterest")

os.makedirs(CHART_DIR, exist_ok=True)


def abbrev_party(p):
    special = {
        "Dravida Munnetra Kazhagam": "DMK",
        "All India Anna Dravida Munnetra Kazhagam": "ADMK",
        "Tamilaga Vettri Kazhagam": "TVK",
        "None of the Above": "NOTA",
        "Independent": "IND",
    }
    if pd.isna(p):
        return ""
    p = str(p).strip()
    if p in special:
        return special[p]
    cleaned = p.replace("(", " ").replace(")", " ")
    parts = cleaned.split()
    letters = [w[0] for w in parts if w and w[0].isalpha()]
    if letters:
        return "".join(l.upper() for l in letters)
    return p[:4].upper()


def find_of_interest(df):
    df["round_no"] = pd.to_numeric(df["round_no"], errors="coerce")
    df["votes_total"] = pd.to_numeric(df["votes_total"], errors="coerce").fillna(0)
    df["votes_current_round"] = pd.to_numeric(
        df["votes_current_round"], errors="coerce"
    ).fillna(0)

    records_meta = []

    for (code, ac_no, cname), sub in df.groupby(
        ["constituency_code", "constituency_no", "constituency_name"]
    ):
        sub = sub.sort_values(["round_no", "candidate"])

        # Final round and early round
        max_round = sub["round_no"].max()
        min_round = sub["round_no"].min()

        final = sub[sub["round_no"] == max_round].copy()
        early = sub[sub["round_no"] == min_round].copy()

        if final.empty or early.empty:
            continue

        final_sorted = final.sort_values("votes_total", ascending=False)
        if len(final_sorted) < 2:
            continue

        winner_row = final_sorted.iloc[0]
        runner_row = final_sorted.iloc[1]

        final_winner = winner_row["candidate"]
        runner_up = runner_row["candidate"]

        early_sorted = early.sort_values("votes_total", ascending=False)
        early_leader = early_sorted.iloc[0]["candidate"]

        leader_changed = (final_winner != early_leader)

        # Final margin
        w_votes = winner_row["votes_total"]
        r_votes = runner_row["votes_total"]
        denom = w_votes + r_votes
        margin = w_votes - r_votes
        margin_pct = (margin / denom) if denom > 0 else 0.0

        tight_margin = (margin_pct < 0.10)

        # Late-round surge for winner or runner-up
        rounds = sorted(sub["round_no"].unique())
        if len(rounds) < 3:
            early_threshold = rounds[0]
        else:
            # early half = first half of rounds by index
            early_cut_idx = len(rounds) // 2
            early_threshold = rounds[early_cut_idx - 1]

        late_surge_flag = False

        for cand in [final_winner, runner_up]:
            csub = sub[sub["candidate"] == cand].copy()
            if csub.empty:
                continue

            early_part = csub[csub["round_no"] <= early_threshold]
            late_part = csub[csub["round_no"] > early_threshold]

            early_vals = early_part["votes_current_round"]
            early_vals_nonzero = early_vals[early_vals > 0]

            if early_vals_nonzero.empty or late_part.empty:
                continue

            avg_prev = early_vals_nonzero.mean()
            avg_late = late_part["votes_current_round"].mean()
            max_late = late_part["votes_current_round"].max()

            if avg_late > 1.5 * avg_prev or max_late > 2.0 * avg_prev:
                late_surge_flag = True
                break

        interesting = leader_changed and (tight_margin or late_surge_flag)

        records_meta.append(
            dict(
                constituency_code=code,
                constituency_no=ac_no,
                constituency_name=cname,
                final_winner=final_winner,
                early_leader=early_leader,
                leader_changed=leader_changed,
                final_margin_votes=margin,
                final_margin_pct=margin_pct,
                late_surge_flag=late_surge_flag,
                interesting=interesting,
            )
        )

    meta_df = pd.DataFrame(records_meta)
    if meta_df.empty:
        return set(), meta_df

    interesting_codes = set(
        meta_df[meta_df["interesting"]]["constituency_code"].unique()
    )
    return interesting_codes, meta_df


def generate_charts(df_interesting):
    df_interesting = df_interesting.copy()
    df_interesting["party_abbr"] = df_interesting["party"].apply(abbrev_party)
    df_interesting["candidate_label"] = (
        df_interesting["candidate"] + " (" + df_interesting["party_abbr"] + ")"
    )
    df_interesting.sort_values(
        ["constituency_no", "round_no", "candidate_label"], inplace=True
    )

    for (code, ac_no, cname), sub in df_interesting.groupby(
        ["constituency_code", "constituency_no", "constituency_name"]
    ):
        sub = sub.sort_values("round_no")

        title = f"AC {int(ac_no)} - {cname}: Round-wise Votes (Top 3, of interest)"

        fig = px.line(
            sub,
            x="round_no",
            y="votes_total",
            color="candidate_label",
            markers=True,
            line_group="candidate_label",
            hover_name="candidate_label",
            hover_data={
                "candidate": True,
                "party": True,
                "round_no": True,
                "votes_total": True,
                "constituency_name": False,
            },
        )

        fig.update_layout(
            title=title,
            legend=dict(
                orientation="h",
                yanchor="top",
                y=-0.15,
                xanchor="center",
                x=0.5,
            ),
            margin=dict(l=80, r=40, t=80, b=120),
        )
        fig.update_xaxes(title_text="Round")
        fig.update_yaxes(title_text="Votes total")

        safe_cname = "".join(ch if ch.isalnum() else "_" for ch in str(cname))
        out_name = os.path.join(
            CHART_DIR,
            f"tn_ac_{int(ac_no)}_{safe_cname}_ofinterest.png",
        )

        fig.write_image(out_name, width=1920, height=1080, scale=1.0)
        print("Chart (of interest):", out_name)


def main():
    df = pd.read_csv(IN_CSV)

    interesting_codes, meta_df = find_of_interest(df)
    print("Interesting constituencies:", len(interesting_codes))

    if not interesting_codes:
        print("No constituencies met the 'of interest' criteria.")
        return

    # Round-wise rows only for those constituencies
    df_interesting = df[df["constituency_code"].isin(interesting_codes)].copy()

    # Merge meta into each row for context
    merged = df_interesting.merge(
        meta_df,
        on=["constituency_code", "constituency_no", "constituency_name"],
        how="left",
    )

    os.makedirs(os.path.dirname(OUT_CSV), exist_ok=True)
    merged.to_csv(OUT_CSV, index=False, encoding="utf-8")
    print("Written of-interest CSV:", OUT_CSV, "rows:", len(merged))

    generate_charts(df_interesting)


if __name__ == "__main__":
    main()