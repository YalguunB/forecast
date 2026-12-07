"""select — загварыг validation-д сонгох (FR-M4, §4.4 «Сонголтын дүрэм»).

Дүрэм: сонгосон түвшинд (цуваа / ADI-CV² бүлэг / нийт) validation-ийн хэмжүүрийн дундаж хамгийн бага
хувилбарыг сонгоно. Гэхдээ энэ нь энгийн арга биш бол энгийн аргуудын (3 сарын дундаж, naive, улирлын naive)
хамгийн сайнтай нь харьцуулна: түүнээс `margin`-аас илүү сайн биш бол тэр энгийн аргыг сонгоно.
margin = 0 үед тэнцсэн тохиолдолд энгийн аргыг сонгоно (ганц суурь загвартай харьцуулахаас илүү хатуу).
Тестийн алдааг энэ модуль хэзээ ч уншихгүй.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# Жишиг болох энгийн аргууд (MODEL_REGISTRY-ийн нэр)
SIMPLE_MODELS = ("ma", "naive", "snaive")


def select_models(metrics: pd.DataFrame, profiles: pd.DataFrame, runs: pd.DataFrame,
                  baseline_run_id: int, level: str, metric: str = "MASE",
                  benchmark_run_ids: list[int] | None = None, margin: float = 0.0) -> pd.DataFrame:
    """metrics: validation-ийн эхлэл тус бүрийн мөр (run_id, series_id, horizon, metric, value).
    profiles: series_id, class. benchmark_run_ids: энгийн аргуудын run (эхнийх нь суурь загвар байвал
    тэнцсэн үед түүнийг сонгоно). Өгөөгүй бол зөвхөн суурь загвар. Буцаах: series_id, horizon, run_id, rule, score."""
    m = metrics[(metrics["metric"] == metric) & metrics["origin_date"].notna()].copy()
    m = m.merge(profiles[["series_id", "class"]], on="series_id", how="left")
    if level == "series":
        m["grp"] = m["series_id"].astype(str)
    elif level == "group":
        m["grp"] = m["class"].fillna("unknown")
    else:
        m["grp"] = "all"
    names = runs.set_index("run_id")["label"].to_dict()
    bench_ids = list(dict.fromkeys([baseline_run_id, *(benchmark_run_ids or [])]))
    out = []
    series_grp = m[["series_id", "grp"]].drop_duplicates()
    for (grp, hz), g in m.groupby(["grp", "horizon"]):
        score = g.groupby("run_id")["value"].mean()        # тодорхойгүй (NaN) утгыг алгасна
        coverage = g.groupby("run_id")["value"].apply(lambda s: s.notna().mean())
        score = score[coverage >= 0.5].dropna()            # хагасаас олонд тодорхойгүй бол оролцохгүй
        bench = [b for b in bench_ids if b in score.index]
        if score.empty:
            chosen, rule = baseline_run_id, f"{metric} тодорхойгүй → суурь загвар"
            val = None
        else:
            best = int(score.idxmin())
            if not bench:
                chosen = best
                rule = f"min mean {metric} ({level}:{grp}) = {score[best]:.4f}; энгийн аргын үнэлгээ алга"
            else:
                # хамгийн сайн энгийн арга; тэнцвэл жагсаалтын эхнийх (суурь загвар)
                bb = min(bench, key=lambda b: (score[b], bench.index(b)))
                if best in bench:
                    chosen = bb
                    kind = "суурь загвар" if bb == baseline_run_id else "энгийн арга"
                    rule = (f"min mean {metric} ({level}:{grp}) = {score[bb]:.4f}: {kind} {names.get(bb, bb)}")
                elif score[best] < score[bb] * (1 - margin):
                    chosen = best
                    rule = (f"min mean {metric} ({level}:{grp}) = {score[best]:.4f} < хамгийн сайн энгийн арга "
                            f"{names.get(bb, bb)} {score[bb]:.4f}")
                    if margin:
                        rule += f" (зөрүү ≥ {margin:.0%})"
                else:
                    chosen = bb
                    rule = (f"{names.get(best, best)} ({score[best]:.4f}) хамгийн сайн энгийн арга "
                            f"{names.get(bb, bb)}-аас ({score[bb]:.4f})"
                            + (f" {margin:.0%}-иас илүү" if margin else "") + " сайн биш → "
                            + ("суурь загвар" if bb == baseline_run_id else "энгийн арга"))
            val = float(score[chosen]) if chosen in score.index else None
        for sid in series_grp.loc[series_grp.grp == grp, "series_id"]:
            out.append({"series_id": int(sid), "horizon": int(hz), "run_id": int(chosen),
                        "rule": rule, "score": val})
    return pd.DataFrame(out)
