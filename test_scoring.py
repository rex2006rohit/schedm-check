"""Quick self-test for scoring and the PDF report. Run:  python test_scoring.py
Use the same hand-calculation idea in your project report (validation of the tool's logic)."""
import pandas as pd

from report import make_pdf
from scoring import band_for, calculate

df = pd.DataFrame([
    # section, category, weight, question, answer
    ["Premises", "Major", 3, "Q1", "Yes"],        # 3 x 1   = 3
    ["Premises", "Minor", 1, "Q2", "No"],         # 1 x 0   = 0
    ["Documentation", "Critical", 5, "Q3", "No"],  # 5 x 0   = 0  (critical gap)
    ["Documentation", "Critical", 5, "Q4", "Partial"],  # 5 x 0.5 = 2.5
    ["Water", "Major", 3, "Q5", "N/A"],           # ignored
], columns=["section", "category", "weight", "question", "answer"])

r = calculate(df)
sec = dict(zip(r["sections"]["section"], r["sections"]["score"]))
assert sec["Premises"] == 75.0, sec            # 3 / 4 x 100
assert sec["Documentation"] == 25.0, sec       # 2.5 / 10 x 100
assert r["overall"] == 39.3, r["overall"]      # 5.5 / 14 x 100 = 39.28...
assert r["band"] == "High risk"
assert len(r["critical_gaps"]) == 1
assert band_for(85) == "Good" and band_for(70) == "Needs improvement" and band_for(10) == "High risk"
assert calculate(pd.DataFrame())["overall"] == 0.0

gaps = df[df["answer"].isin(["No", "Partial"])].assign(note="Tom & Jerry <b>", capa="Corrective action: test")
pdf = make_pdf("Test Unit & Co", "2026-12-13", r["overall"], r["band"], r["sections"], gaps)
assert pdf[:4] == b"%PDF"
print("All tests passed.")
