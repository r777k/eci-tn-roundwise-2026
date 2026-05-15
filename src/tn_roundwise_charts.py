# tn_roundwise_charts.py

import os
import re
import math
import time
import zipfile
import argparse
import logging

import pandas as pd
import plotly.express as px

from bs4 import BeautifulSoup
from config import BASE_URL, ELECTION_PATH, BASE, ROUNDWISE_URL_TEMPLATE, STATE_CODE, N_AC, OUT_DIR


# Prefer curl_cffi (better at mimicking a real browser); fall back to requests
try:
    from curl_cffi import requests as c_requests
except ImportError:
    c_requests = None
import requests as std_requests

CSV_PATH = os.path.join(OUT_DIR, "tn_roundwise_results.csv")
CHART_DIR = os.path.join(OUT_DIR, "tn_charts_labeled")
ZIP_PREFIX = os.path.join(OUT_DIR, "tn_roundwise_charts_labeled_part")

os.makedirs(CHART_DIR, exist_ok=True)

# Configure basic logging settings
logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s - %(levelname)s - %(message)s'
)
log = logging.getLogger(__name__)


# ---------- 1. Helper: HTTP GET with browser-like headers ----------

SESSION = std_requests.Session()

BASE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": (
        "text/html,application/xhtml+xml,application/xml;q=0.9,"
        "image/avif,image/webp,image/apng,*/*;q=0.8,"
        "application/signed-exchange;v=b3;q=0.7"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Referer": f"{BASE}/partywiseresult-{STATE_CODE}.htm",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}


def fetch(url, max_retries=4, sleep_sec=1.5):
    """
    Fetch a URL with retries and browser-like headers.
    Uses curl_cffi (impersonate=chrome) if available, else requests.
    """
    for attempt in range(1, max_retries + 1):
        if c_requests is not None:
            resp = c_requests.get(
                url,
                impersonate="chrome",
                timeout=20,
            )
        else:
            SESSION.headers.update(BASE_HEADERS)
            resp = SESSION.get(url, timeout=20)

        log.info("URL:%s Status code:%d",url, resp.status_code)


        if resp.status_code == 200:
            return resp.text
        if resp.status_code in (403, 429, 500, 503):
            time.sleep(sleep_sec * attempt)
            continue
        resp.raise_for_status()
    raise RuntimeError(f"Failed to fetch {url} after {max_retries} tries")


# ---------- 2. Parser: extract all rounds and candidates from one AC page ----------

def parse_roundwise_page(html, ac_no_expected):
    """
    Parse one RoundwiseS22X.htm page and return:
      ac_no, ac_name, rows

    rows is a list of dicts with keys:
      round_no, vote_type, candidate, party,
      votes_prev_rounds, votes_current_round, votes_total
    """
    soup = BeautifulSoup(html, "lxml")

    # --- 2.1 AC number and name from <h2> ---

    h2 = soup.find("h2")
    if not h2:
        raise ValueError("No <h2> heading found on page")

    # e.g. <h2>Assembly Constituency <span>1 - GUMMIDIPOONDI</span><strong>Tamil Nadu</strong></h2>
    heading_text = h2.get_text(" ", strip=True)
    # "Assembly Constituency 1 - GUMMIDIPOONDI Tamil Nadu"

    m = re.search(r"Assembly Constituency\s*(\d+)\s*-\s*([^(]+)", heading_text)
    if not m:
        raise ValueError(f"Could not parse AC heading: {heading_text}")

    ac_no = int(m.group(1))
    ac_name = m.group(2).strip()

    if ac_no != ac_no_expected:
        log.warning("Warning: expected AC: %3d, parsed AC: %3d: {%s}", ac_no_expected, ac_no, heading_text)


    # --- 2.2 For each round: div.custom-table.tabcontent id=tab1/tab2/... ---

    rows = []

    def has_custom_tabcontent(cls):
        if not cls:
            return False
        parts = cls.split()
        return ("custom-table" in parts) and ("tabcontent" in parts)

    for div in soup.find_all("div", class_=has_custom_tabcontent):
        tab_id = div.get("id", "")
        round_no = None
        vote_type = ""

        table = div.find("table")
        if not table:
            continue

        thead = table.find("thead")
        if not thead:
            continue
        head_rows = thead.find_all("tr")
        if not head_rows:
            continue

        # First header row: "Round 1 EVM Votes"
        first_th = head_rows[0].find("th")
        if first_th:
            header = first_th.get_text(" ", strip=True)
            m_round = re.search(r"Round\s+(\d+)\s*(.*)", header, re.IGNORECASE)
            if m_round:
                round_no = int(m_round.group(1))
                vote_type = m_round.group(2).strip()

        # Fallback: round number from tab id "tabX"
        if round_no is None and tab_id.startswith("tab"):
            try:
                round_no = int(tab_id[3:])
            except ValueError:
                round_no = 0

        # Second header row: column names
        if len(head_rows) >= 2:
            col_ths = head_rows[-1].find_all("th")
        else:
            col_ths = thead.find_all("th")

        col_headers = [th.get_text(" ", strip=True) for th in col_ths]

        def col_index(name_fragment):
            for idx, h in enumerate(col_headers):
                if name_fragment.lower() in h.lower():
                    return idx
            return None

        idx_cand = col_index("Candidate")
        idx_party = col_index("Party")
        idx_prev = col_index("Previous")
        idx_curr = col_index("Current")
        idx_total = col_index("Total")

        tbody = table.find("tbody")
        if not tbody:
            continue

        for tr in tbody.find_all("tr"):
            tds = tr.find_all("td")
            if not tds:
                continue

            cand = tds[idx_cand].get_text(strip=True) if idx_cand is not None else ""
            party = tds[idx_party].get_text(strip=True) if idx_party is not None else ""

            # Skip grand total rows
            if cand.upper() == "TOTAL" and not party:
                continue

            def to_int(idx):
                if idx is None or idx >= len(tds):
                    return 0
                txt = tds[idx].get_text(strip=True).replace(",", "")
                return int(txt) if txt.isdigit() else 0

            prev_v = to_int(idx_prev)
            curr_v = to_int(idx_curr)
            tot_v = to_int(idx_total)

            rows.append(
                dict(
                    round_no=round_no if round_no is not None else 0,
                    vote_type=vote_type,
                    candidate=cand,
                    party=party,
                    votes_prev_rounds=prev_v,
                    votes_current_round=curr_v,
                    votes_total=tot_v,
                )
            )

    return ac_no, ac_name, rows


# ---------- 3. Scrape all ACs and build CSV ----------

def scrape_all_to_csv(start_ac, end_ac):
    all_records = []

    for ac_no in range(start_ac, end_ac + 1):
        url = f"{BASE}/Roundwise{STATE_CODE}{ac_no}.htm?ac={ac_no}"

        try:
            html = fetch(url)
        except Exception as e:
            log.error("AC %3d: failed to fetch %s: {%s}", ac_no, url, e)
            continue

        try:
            parsed_ac_no, ac_name, rows = parse_roundwise_page(html, ac_no)
        except Exception as e:
            log.error("AC %3d: parse error: {%s}", ac_no, e)

            continue

        for r in rows:
            rec = {
                "state": "Tamil Nadu",
                "constituency_code": f"{STATE_CODE}-{parsed_ac_no:03d}",
                "constituency_no": parsed_ac_no,
                "constituency_name": ac_name,
                "round_no": r["round_no"],
                "vote_type": r["vote_type"],
                "candidate": r["candidate"],
                "party": r["party"],
                "votes_prev_rounds": r["votes_prev_rounds"],
                "votes_current_round": r["votes_current_round"],
                "votes_total": r["votes_total"],
            }
            all_records.append(rec)

        log.info("AC %3d - %s: %d rows", parsed_ac_no, ac_name, len(rows))

    os.makedirs(OUT_DIR, exist_ok=True)
    df = pd.DataFrame(all_records)
    if df.empty:
        log.warning("No data scraped; CSV will not be written.")
        return None

    df.sort_values(["constituency_no", "round_no", "candidate"], inplace=True)
    df.to_csv(CSV_PATH, index=False, encoding="utf-8")
    log.info("Saved CSV: {%s}", CSV_PATH)
    return df


# ---------- 4. Filter to top-3 per AC and add labels ----------

def prepare_top3_with_labels(df):
    # Ensure numeric
    df["round_no"] = pd.to_numeric(df["round_no"], errors="coerce")
    df["votes_total"] = pd.to_numeric(df["votes_total"], errors="coerce").fillna(0)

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
    last_round["rank"] = last_round.groupby("constituency_code")["votes_total"] \
                                   .rank(method="first", ascending=False)

    top3 = last_round[last_round["rank"] <= 3].copy()

    key_cols = ["constituency_code", "candidate", "party"]
    merged = df.merge(top3[key_cols], on=key_cols, how="inner")

    # Party abbreviations
    special = {
        "Dravida Munnetra Kazhagam": "DMK",
        "All India Anna Dravida Munnetra Kazhagam": "ADMK",
        "Tamilaga Vettri Kazhagam": "TVK",
        "None of the Above": "NOTA",
        "Independent": "IND",
    }

    def abbrev_party(p):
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

    merged["party_abbr"] = merged["party"].apply(abbrev_party)
    merged["candidate_label"] = merged["candidate"] + " (" + merged["party_abbr"] + ")"
    merged.sort_values(["constituency_no", "round_no", "candidate_label"], inplace=True)
    return merged


# ---------- 5. Generate charts ----------

def generate_charts(merged):
    for (code, ac_no, cname), sub in merged.groupby(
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

        fig.update_layout(
            title=title,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.05,
                xanchor="center",
                x=0.5,
            ),
        )
        fig.update_xaxes(title_text="Round")
        fig.update_yaxes(title_text="Votes total")

        safe_cname = "".join(ch if ch.isalnum() else "_" for ch in str(cname))
        out_name = os.path.join(
            CHART_DIR,
            f"tn_ac_{int(ac_no)}_{safe_cname}.png",
        )
        fig.write_image(out_name)
        log.info("Chart: {%s}", out_name)



# ---------- 6. Zip charts into parts ----------

def zip_charts(max_per_zip=60):
    all_png = sorted(
        f for f in os.listdir(CHART_DIR)
        if f.lower().endswith(".png")
    )
    num_png = len(all_png)
    if num_png == 0:
        log.warning("No charts to zip.")
        return

    num_parts = math.ceil(num_png / max_per_zip)
    for part in range(num_parts):
        start = part * max_per_zip
        end = min((part + 1) * max_per_zip, num_png)
        subset = all_png[start:end]
        zip_path = f"{ZIP_PREFIX}{part+1}.zip"
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for fname in subset:
                full_path = os.path.join(CHART_DIR, fname)
                zf.write(full_path, arcname=fname)
        log.info("Created ZIP: {%s} with %d charts", zip_path, len(subset))


# ---------- 7. Main ----------

def main():

    parser = argparse.ArgumentParser(
        description="Scrape round-wise ECI results for Tamil Nadu S22"
    )
    parser.add_argument("--start-ac", type=int, default=1)
    parser.add_argument("--end-ac", type=int, default=N_AC)
    args = parser.parse_args()

    df = scrape_all_to_csv(start_ac=args.start_ac, end_ac=args.end_ac)
    if df is None or df.empty:
        log.error("No data scraped, aborting chart generation.")
        return
    merged = prepare_top3_with_labels(df)
    generate_charts(merged)
    zip_charts()

if __name__ == "__main__":
    main()