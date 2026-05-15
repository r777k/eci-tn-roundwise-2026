# ECI Tamil Nadu 2026 Round-wise Results

This project scrapes round-wise Assembly election results for Tamil Nadu (state code `S22`) from the Election Commission of India (ECI) website, builds consolidated CSV datasets, and generates visualizations to analyze counting trends.[web:283][web:284]

The primary focus is on:

- Extracting **round-wise vote tables** for all 234 Assembly constituencies.
- Computing **top 3 candidates** per constituency by final round totals.
- Generating **high-resolution charts** of cumulative votes per round.
- Flagging **“of interest”** constituencies where trends change meaningfully during counting.

---

## Data source

All data is sourced from the official ECI results portal for Assembly Elections 2026:

- Base: `https://results.eci.gov.in/ResultAcGenMay2026`  
- Tamil Nadu state code: `S22`  
- Example round-wise page (AC 21 – Anna Nagar):  
  `https://results.eci.gov.in/ResultAcGenMay2026/RoundwiseS2221.htm?ac=21`[web:283][web:284]

> ECI disclaimer (summarised): data is as filled by Returning Officers; final figures for each AC/PC will be published in Form-20.[web:283]

Please respect ECI’s terms of use and be considerate about scraping frequency.

---

## Features

- **Full scrape of Tamil Nadu round-wise results**
  - Iterates all 234 ACs (1–234).
  - Parses every round’s EVM vote table from the `tab1`, `tab2`, … sections already present in the HTML (no API reverse-engineering or JS execution).[file:282]
  - Builds `tn_roundwise_results.csv` with one row per candidate per round.

- **Top-3 candidate analysis**
  - Computes final round totals for each candidate in every constituency.
  - Selects the top 3 candidates per AC based on final `votes_total`.
  - Outputs `tn_roundwise_results_top3.csv`.

- **Visualization**
  - Generates 1920×1080 PNG charts of cumulative votes per round for the top 3 candidates, one chart per AC.
  - Candidate labels show as `Name (PARTY_ABBR)` (e.g., `C. Joseph Vijay (TVK)`).
  - Legends are positioned outside the plot area to avoid overlapping titles or data.

- **“Of interest” constituencies**
  - Identifies constituencies where:
    - The final winner differs from the early leader, and
    - The final margin is tight (e.g., < 10%), or
    - Late rounds show unusually large vote additions (50–100%+ above earlier rounds).
  - Writes `tn_roundwise_results_ofinterest.csv`.
  - Generates focused charts for these constituencies.

---

## Project structure

Recommended layout:

```text
eci-tn-roundwise-2026/
  README.md
  LICENSE
  requirements.txt
  .gitignore

  src/
    tn_roundwise_charts.py          # Scrape + full CSV + charts + zips
    script_1_top3_from_full.py      # Build top-3 CSV
    script_2_charts_from_top3.py    # High-res charts from top-3
    script_3_ofinterest.py          # Trend analysis and of-interest charts
    config.py                        # (optional) BASE_URL, STATE_CODE, N_AC, OUT_DIR

  output_tn/                         # Generated CSVs and PNGs (git-ignored)
```

Generated artefacts under `output_tn/` are not committed to git.

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/<your-username>/eci-tn-roundwise-2026.git
cd eci-tn-roundwise-2026
```

### 2. Create and activate a virtual environment (optional but recommended)

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

`requirements.txt` should contain at least:

```text
pandas
plotly
kaleido
beautifulsoup4
lxml
requests
curl_cffi
```

- `curl_cffi` is used (if available) to impersonate Chrome and reduce 403 responses from the ECI CDN.  
- `kaleido` is required by Plotly to export charts as PNGs.

---

## Usage

All commands below assume you are running from the project root and have `src/` on your Python path (or you call scripts as `python src/<name>.py`).

### 1. Scrape data and generate initial charts

This is the main end-to-end script.

```bash
python src/tn_roundwise_charts.py
```

What it does:

1. For each AC from 1 to 234:
   - Fetches `RoundwiseS22{ac}.htm?ac={ac}`.
   - Parses all `div.custom-table.tabcontent` blocks (`tab1`, `tab2`, …) that hold round-wise tables.[file:282]
   - Extracts:
     - `state`
     - `constituency_code` (e.g., `S22-001`)
     - `constituency_no`
     - `constituency_name`
     - `round_no`
     - `vote_type` (e.g., `EVM Votes`)
     - `candidate`
     - `party`
     - `votes_prev_rounds`
     - `votes_current_round`
     - `votes_total`[file:282]

2. Concatenates all rows into a single DataFrame and writes:

   - `output_tn/tn_roundwise_results.csv`

3. Computes top-3 candidates per AC by final `votes_total` and generates charts:

   - `output_tn/tn_charts_labeled/tn_ac_<ACNO>_<CONSTITUENCY>.png`

4. Zips charts in batches (e.g., 60 per zip):

   - `output_tn/tn_roundwise_charts_labeled_part1.zip`
   - `output_tn/tn_roundwise_charts_labeled_part2.zip`
   - …

You should see logs like:

```text
URL:https://results.eci.gov.in/ResultAcGenMay2026/RoundwiseS221.htm?ac=1 Status code:200
AC   1 - GUMMIDIPOONDI: 140 rows
...
Saved CSV: output_tn/tn_roundwise_results.csv
Chart: output_tn/tn_charts_labeled/tn_ac_1_GUMMIDIPOONDI.png
...
Created ZIP: output_tn/tn_roundwise_charts_labeled_part1.zip with 60 charts
```

> Note: If you run into HTTP 403 issues, check network restrictions and ensure `curl_cffi` is installed (so the script can impersonate a browser more closely).

---

### 2. Build top-3 dataset from full CSV

If you want a lighter dataset with only the top 3 candidates per constituency:

```bash
python src/script_1_top3_from_full.py
```

Inputs:

- `output_tn/tn_roundwise_results.csv`

Outputs:

- `output_tn/tn_roundwise_results_top3.csv`

Logic:

- For each `(constituency_code, candidate, party)`, take the last round (`max(round_no)`) and use `votes_total` as the final tally.
- Rank candidates within each constituency by final `votes_total`.
- Keep candidates with rank ≤ 3.
- Filter the original CSV so **all rounds** are preserved, but only for those top-3 candidates.

---

### 3. Regenerate high-resolution charts from top-3 CSV

To re-run visualization with more control over size and legend placement:

```bash
python src/script_2_charts_from_top3.py
```

Inputs:

- `output_tn/tn_roundwise_results_top3.csv`

Outputs:

- `output_tn/tn_charts_labeled_from_top3/tn_ac_<ACNO>_<CONSTITUENCY>.png`

Chart characteristics:

- 1920×1080 resolution (suitable for presentations).  
- Lines show cumulative `votes_total` per `round_no`.  
- Legend placed outside the main plot area (bottom by default) to avoid overlapping the title or data.  
- Candidate labels in legend and hover are in the form `Name (PARTY_ABBR)`.

You can tweak legend placement by editing the `legend` and `margin` settings in `script_2_charts_from_top3.py`.

---

### 4. Analyze “of interest” constituencies

To identify constituencies where counting trends are notable and build focused charts:

```bash
python src/script_3_ofinterest.py
```

Inputs:

- `output_tn/tn_roundwise_results_top3.csv`

Outputs:

- `output_tn/tn_roundwise_results_ofinterest.csv`
- `output_tn/tn_charts_ofinterest/tn_ac_<ACNO>_<CONSTITUENCY>_ofinterest.png`

Heuristics used:

For each constituency:

1. **Leader change**

   - Early leader: candidate with highest `votes_total` in the **first round**.
   - Final winner: candidate with highest `votes_total` in the **last round**.
   - Flag `leader_changed = (early_leader != final_winner)`.

2. **Tight final margin**

   - At the final round, consider the winner and runner‑up.
   - Compute:
     - `margin = winner_votes - runner_up_votes`
     - `margin_pct = margin / (winner_votes + runner_up_votes)`
   - Flag `tight_margin` if `margin_pct < 0.10`.

3. **Late-round vote surge**

   - Split rounds into “early” and “late” by their position in the sequence.
   - For the final winner and runner‑up:
     - Compute average `votes_current_round` over early rounds (`avg_prev`).
     - Compute average and max over late rounds.
     - Flag a surge if:
       - `avg_late > 1.5 * avg_prev` (50%+ higher late average), **or**
       - any late-round `votes_current_round > 2.0 * avg_prev` (100%+ spike).

4. **Of interest**

   - A constituency is marked `interesting` if:

     ```text
     leader_changed
       AND (tight_margin OR late_surge_flag)
     ```

These flags and values are stored in `tn_roundwise_results_ofinterest.csv` for each row, and charts are generated only for the interesting constituencies.

You can tune thresholds (`0.10`, `1.5`, `2.0`) directly in `script_3_ofinterest.py` to make the filter stricter or looser.

---

## Configuration and extensibility

Although this project is currently focused on Tamil Nadu 2026 (`S22`, 234 ACs), the scraper is written in a way that can be extended to other states and years that share the same HTML structure:

- The URL pattern `Roundwise{STATE_CODE}{ac}.htm?ac={ac}` is configurable.
- The parser targets generic structures:
  - `div.custom-table.tabcontent` containers,
  - Header `Round X <vote type>`,
  - Standard columns (`Candidate`, `Party`, `Votes Brought From Previous Rounds`, `Current Round`, `Total`).[file:282]

To adapt to another state/year:

1. Update `STATE_CODE`, `N_AC`, and `BASE_URL` / `ELECTION_PATH` (or expose them via a `config.py` or CLI arguments).
2. Manually inspect one or two `Roundwise` pages for that state to confirm the DOM is compatible.
3. Run the scraper on a subset of ACs first (e.g., 1–10) and inspect the CSV.

If the HTML structure differs, you may need to adjust `parse_roundwise_page`.

---

## Caveats and disclaimers

- **Unofficial tooling**: This project is not affiliated with the Election Commission of India. It is a convenience layer over the public ECI website.
- **Data accuracy**: Data depends on the correctness of the ECI HTML pages and the scraping logic. Always cross-check with official sources (especially Form-20) for any critical use.
- **Website changes**: If ECI changes the HTML structure, the scraper may break and require updates.
- **Rate limiting and terms of use**: Be respectful of the ECI infrastructure. Avoid excessive parallelism or rapid repeated scraping.

---

## License

MIT License

---

## Contributions

Contributions and suggestions are welcome. Possible areas for improvement:

- Support multiple states/years via configuration.
- Add CLI arguments for state, year, and AC ranges.
- Add tests with saved HTML fixtures for robust parsing.
- Provide Jupyter notebooks with additional exploratory analysis.

Feel free to open issues or pull requests with enhancements or bugfixes.