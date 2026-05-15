# src/config.py
BASE_URL = "https://results.eci.gov.in"
ELECTION_PATH = "ResultAcGenMay2026"   # or ResultAcGenMar2022
BASE = f"{BASE_URL}/{ELECTION_PATH}"
#BASE = "https://results.eci.gov.in/ResultAcGenMay2026"
ROUNDWISE_URL_TEMPLATE = BASE + "/Roundwise{state}{ac}.htm?ac={ac}"
STATE_CODE = "S22"      # Tamil Nadu
N_AC = 234 #Number of Assembly Constituencies in S22
OUT_DIR = "output_tn"