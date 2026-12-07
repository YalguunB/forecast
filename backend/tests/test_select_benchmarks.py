"""Сонголтын дүрэм (6-р шүүмж): сонгосон загварыг ганц суурьтай биш, бүх энгийн аргын (3 сарын дундаж,
naive, улирлын naive) хамгийн сайнтай нь харьцуулна; margin-аас илүү сайн биш бол энгийн аргыг авна."""
import pandas as pd
import pytest

from fcsys.engine.protocol import ProtocolError, normalize_protocol
from fcsys.engine.select import select_models

RUNS = pd.DataFrame({"run_id": [1, 2, 3, 4], "label": ["ma", "naive", "snaive", "ets"]})
PROF = pd.DataFrame({"series_id": [10, 11], "class": ["smooth", "smooth"]})


def _metrics(scores: dict[int, float]) -> pd.DataFrame:
    rows = []
    for rid, v in scores.items():
        for sid in (10, 11):
            for o in ("2024-01-01", "2024-02-01"):
                rows.append({"run_id": rid, "series_id": sid, "horizon": 1, "metric": "WAPE", "value": v,
                             "origin_date": pd.Timestamp(o)})
    return pd.DataFrame(rows)


def _pick(scores, margin=0.0):
    sel = select_models(_metrics(scores), PROF, RUNS, 1, "global", "WAPE", benchmark_run_ids=[1, 2, 3], margin=margin)
    assert sel["run_id"].nunique() == 1
    return int(sel["run_id"].iloc[0]), sel["rule"].iloc[0]


def test_complex_model_beats_best_simple():
    chosen, rule = _pick({1: 0.15, 2: 0.12, 3: 0.20, 4: 0.10})
    assert chosen == 4 and "naive" in rule          # харьцуулсан нь суурь биш, хамгийн сайн энгийн арга (naive)


def test_simple_method_wins_when_best():
    chosen, _ = _pick({1: 0.15, 2: 0.09, 3: 0.20, 4: 0.10})
    assert chosen == 2                              # naive хамгийн бага → naive (өмнө нь ч ижил)


def test_tie_prefers_simple_baseline():
    chosen, _ = _pick({1: 0.10, 2: 0.10, 3: 0.20, 4: 0.10})
    assert chosen == 1                              # тэнцвэл суурь загвар


def test_margin_requires_clear_gain():
    assert _pick({1: 0.15, 2: 0.12, 3: 0.20, 4: 0.10}, margin=0.2)[0] == 2   # 0.10 ≥ 0.12·0.8 → энгийн арга
    assert _pick({1: 0.15, 2: 0.12, 3: 0.20, 4: 0.09}, margin=0.2)[0] == 4   # 0.09 < 0.096 → нарийн загвар


def test_protocol_margin_default_and_bounds():
    assert normalize_protocol({})["selection_margin"] == 0.0
    with pytest.raises(ProtocolError):
        normalize_protocol({"selection_margin": 0.7})
