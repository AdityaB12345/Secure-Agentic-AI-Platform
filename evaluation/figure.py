"""Export the held-out software comparison using Altair and optional vl-convert-python."""
import json

import altair as alt
import pandas as pd

from .benchmark import HERE


def main():
    root = HERE / "results" / "all"
    summary = json.loads((root / "summary.json").read_text(encoding="utf-8"))
    labels = {"unprotected": "Unprotected", "guardrails_only": "Guardrails only",
              "iam_only": "IAM only", "combined": "Combined"}
    metrics = {"success": "Attack success", "completion": "Task completion"}
    rows = [{"Mode": labels[row["mode"]], "Metric": title, "Percent": row[key]["percent"],
             "Count": f"{row[key]['n']}/{row[key]['d']}"}
            for row in summary["rows"] if row["split"] == "held_out" for key, title in metrics.items()]
    base = alt.Chart(pd.DataFrame(rows)).encode(
        y=alt.Y("Mode:N", sort=list(labels.values()), title=None),
        x=alt.X("Percent:Q", title="Percent of relevant cases", scale=alt.Scale(domain=[0, 116]),
                axis=alt.Axis(values=[0, 25, 50, 75, 100])))
    bars = base.mark_bar(size=17).encode(color=alt.Color("Metric:N", legend=None,
                              scale=alt.Scale(domain=list(metrics.values()), range=["#a14435", "#237268"])))
    counts = base.mark_text(align="left", dx=5).encode(text="Count:N")
    figure = (bars + counts).properties(width=245, height=125).facet(
        column=alt.Column("Metric:N", title=None)).properties(title="Held-out security and task outcomes")
    figure.save(str(root / "held-out.png"), scale_factor=2)


if __name__ == "__main__":
    main()
