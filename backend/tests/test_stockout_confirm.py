"""Тооцоолсон нөөц тасалдлыг менежер батлах (7-р шүүмж, DQ-12): систем санал болгоно, хүн шийднэ.
«Үгүй» гэвэл дахин байгуулахад тэр өдрүүд тасалдал биш (эрэлтэд 0) болно."""
import io
import json

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from fcsys.api.core import hash_password
from fcsys.engine import grid
from fcsys.engine import validate as dq
from fcsys.engine.worker import drain

GAP = ("2024-06-10", "2024-06-29")       # 20 хоног зарагдаагүй — өдөр бүр зарагддаг бараанд тасалдал бололтой


def _sales_csv() -> bytes:
    days = pd.date_range("2024-01-01", "2024-12-31", freq="D")
    rows, n = [], 0
    for d in days:
        for item in ("P1", "P2"):
            if item == "P1" and GAP[0] <= d.strftime("%Y-%m-%d") <= GAP[1]:
                continue
            n += 1
            rows.append({"sale_date": d.strftime("%Y-%m-%d"), "item": item, "store": "S1", "quantity": 4,
                         "uom": "ширхэг", "receipt_no": f"R{n}"})
    buf = io.StringIO()
    pd.DataFrame(rows).to_csv(buf, index=False)
    return buf.getvalue().encode()


def test_grid_keeps_rejected_run_as_zero_demand():
    state = np.array(["sold"] * 40 + ["unknown"] * 15 + ["sold"] * 5, dtype=object)
    qty = np.where(state == "sold", 3.0, 0.0)
    s1 = state.copy()
    grid.estimate_stockouts(s1, qty)
    assert (s1[40:55] == "stockout_est").all() and s1[39] == "sold_out"
    s2 = state.copy()
    keep = np.zeros(len(state), dtype=bool)
    keep[40:55] = True
    grid.estimate_stockouts(s2, qty, keep)
    assert (s2[40:55] == "unknown").all() and s2[39] == "sold"          # үгүйсгэсэн → тэмдэглэхгүй


def test_series_check_lists_each_run():
    days = pd.date_range("2024-01-01", periods=60, freq="D")
    st = ["sold"] * 20 + ["stockout_est"] * 10 + ["sold"] * 10 + ["stockout_est"] * 5 + ["sold"] * 15
    daily = pd.DataFrame({"product_id": "P1", "branch_id": "S1", "day": days, "sales_qty": 1.0, "day_state": st})
    runs = [i for i in dq.series_level_checks(daily) if i.rule_id == "DQ-12"]
    assert [i.original_value for i in runs] == ["2024-01-21/2024-01-30", "2024-02-10/2024-02-14"]
    assert all(i.severity == "warning" for i in runs)


@pytest.fixture(scope="module")
def client(database):
    from fcsys.api.main import app
    with TestClient(app) as c:
        yield c


def test_manager_confirms_or_rejects_stockout(client, database):
    from fcsys.db import connect
    with connect(database["app"]) as conn:
        conn.execute("INSERT INTO governance.app_user (username, password_hash, roles, branches) "
                     "VALUES ('stock_mgr', %s, '{manager}', '{*}') ON CONFLICT (username) DO NOTHING",
                     (hash_password("stock-pass-1"),))
        conn.commit()
    tok = client.post("/api/v1/auth/token", data={"username": "stock_mgr", "password": "stock-pass-1"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    ds = client.post("/api/v1/datasets", headers=h, json={"name": "Тасалдал"}).json()["id"]
    mapping = {"txn_date": "sale_date", "product_id": "item", "branch_id": "store", "qty": "quantity",
               "unit": "uom", "txn_id": "receipt_no"}
    r = client.post(f"/api/v1/datasets/{ds}/versions", headers=h,
                    files={"file": ("t.csv", _sales_csv(), "text/csv")},
                    data={"mapping": json.dumps(mapping), "date_format": "%Y-%m-%d"})
    assert r.status_code == 202, r.text
    vid = r.json()["version_id"]
    drain()

    items = client.get(f"/api/v1/dataset-versions/{vid}/issues?rule_id=DQ-12", headers=h).json()["items"]
    assert len(items) == 1 and items[0]["product_id"] == "P1"
    issue = items[0]
    assert issue["original_value"] == f"{GAP[0]}/{GAP[1]}"
    sid = issue["series_id"]

    def gap_states():
        days = client.get(f"/api/v1/dataset-versions/{vid}/series/{sid}/days", headers=h).json()
        return {d["state"] for d in days if GAP[0] <= str(d["day"])[:10] <= GAP[1]}

    assert gap_states() == {"stockout_est"}

    # Буруу шийдвэр: тасалдлыг «хасах», бусад дүрэмд «үгүй»
    bad = client.patch(f"/api/v1/issues/{issue['id']}", headers=h, json={"action": "excluded", "reason": "буруу"})
    assert bad.status_code == 422
    bad = client.post(f"/api/v1/dataset-versions/{vid}/issues/bulk", headers=h,
                      json={"rule_id": "DQ-03", "action": "rejected", "reason": "буруу"})
    assert bad.status_code == 422

    # Менежер: «Үгүй, эрэлт байгаагүй» → дахин байгуулахад тасалдал биш
    r = client.patch(f"/api/v1/issues/{issue['id']}", headers=h,
                     json={"action": "rejected", "reason": "засварын улмаас худалдаа зогссон"})
    assert r.status_code == 200 and r.json()["action"] == "rejected"
    client.post(f"/api/v1/dataset-versions/{vid}/apply", headers=h)
    drain()
    assert gap_states() == {"unknown"}            # эрэлтэд 0 болж орно (TARGET_RULES)

    # Шийдвэр хадгалагдсан, асуудлын анхны утга хэвээр
    again = client.get(f"/api/v1/dataset-versions/{vid}/issues?rule_id=DQ-12", headers=h).json()["items"]
    assert again[0]["action"] == "rejected" and again[0]["original_value"] == issue["original_value"]
