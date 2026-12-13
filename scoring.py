"""Scoring logic for SchedM-Check.

Answer values: Yes = 1, Partial = 0.5, No = 0. "N/A" rows are left out of the score.
Section score (%) = sum(weight * value) / sum(weight of applicable rows) * 100
"""
import pandas as pd

ANSWERS = ["Yes", "Partial", "No", "N/A"]
VALUE = {"Yes": 1.0, "Partial": 0.5, "No": 0.0}
CATEGORY_RANK = {"Critical": 0, "Major": 1, "Minor": 2}

# Score bands are a design choice: confirm them with your experts and write the reason in your report.
BANDS = [(85.0, "Good"), (60.0, "Needs improvement"), (0.0, "High risk")]


def band_for(score: float) -> str:
    for limit, name in BANDS:
        if score >= limit:
            return name
    return BANDS[-1][1]


def calculate(df: pd.DataFrame) -> dict:
    """df needs columns: section, category, weight, question, answer.

    Returns a dict: overall (float), band (str), sections (DataFrame: section, score),
    critical_gaps (DataFrame of Critical rows answered No), answered (int).
    """
    empty = pd.DataFrame(columns=["section", "category", "weight", "question", "answer"])
    if df is None or df.empty:
        return {"overall": 0.0, "band": band_for(0.0), "answered": 0,
                "sections": pd.DataFrame(columns=["section", "score"]), "critical_gaps": empty}

    d = df[df["answer"].isin(VALUE.keys())].copy()
    if d.empty:
        return {"overall": 0.0, "band": band_for(0.0), "answered": 0,
                "sections": pd.DataFrame(columns=["section", "score"]), "critical_gaps": empty}

    d["weight"] = d["weight"].astype(float)
    d["got"] = d["answer"].map(VALUE) * d["weight"]
    g = d.groupby("section", sort=False).agg(got=("got", "sum"), total=("weight", "sum"))
    sections = (g["got"] / g["total"] * 100).round(1).reset_index()
    sections.columns = ["section", "score"]
    overall = round(float(d["got"].sum() / d["weight"].sum() * 100), 1)
    critical = d[(d["category"] == "Critical") & (d["answer"] == "No")]
    return {"overall": overall, "band": band_for(overall), "answered": int(len(d)),
            "sections": sections, "critical_gaps": critical}
