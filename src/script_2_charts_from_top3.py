# script_2_charts_from_top3.py

import os
import pandas as pd
import plotly.express as px

IN_CSV = os.path.join("output_tn", "tn_roundwise_results_top3.csv")
CHART_DIR = os.path.join("output_tn", "tn_charts_labeled_from_top3")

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


def main():
    df = pd.read_csv(IN_CSV)

    df["round_no"] = pd.to_numeric(df["round_no"], errors="coerce")
    df["votes_total"] = pd.to_numeric(df["votes_total"], errors="coerce").fillna(0)

    df["party_abbr"] = df["party"].apply(abbrev_party)
    df["candidate_label"] = df["candidate"] + " (" + df["party_abbr"] + ")"

    df.sort_values(["constituency_no", "round_no", "candidate_label"], inplace=True)

    for (code, ac_no, cname), sub in df.groupby(
        ["constituency_code", "constituency_no", "constituency_name"]
    ):
        sub = sub.sort_values("round_no")

        title = f"AC {int(ac_no)} - {cname}: Round-wise Votes (Top 3)"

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

        # Legend at bottom, outside plot area, to avoid overlap
        fig.update_layout(
            title=title,
            legend=dict(
                orientation="h",
                yanchor="top",
                y=-0.15,           # push legend below plot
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
            f"tn_ac_{int(ac_no)}_{safe_cname}.png",
        )

        # 1920x1080
        fig.write_image(out_name, width=1920, height=1080, scale=1.0)
        print("Chart:", out_name)


if __name__ == "__main__":
    main()