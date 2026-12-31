# -*- coding: utf-8 -*-
import json
import numpy as np
import pandas as pd
from config import EVENTS_DIR, ENC, OUT_DIR
from db import init_db
import xaj_model as x

def replay_and_compare(fid: int):
    con = init_db()
    r = con.execute("SELECT input_snapshot_json,q_json,event_id FROM forecasts WHERE id=?",
                    (fid,)).fetchone()
    con.close()
    if not r:
        raise ValueError("预报不存在")
    snap = json.loads(r[0]); Q_saved = np.array(json.loads(r[1]))
    res = x.simulate(np.array(snap["P"]), np.array(snap["EM"]),
                     snap["params"], snap["state0"])
    diff = float(np.max(np.abs(res["Q"] - Q_saved)))
    df = pd.read_csv(EVENTS_DIR / f"{r[2]}.csv", encoding=ENC)
    Qo = df["实测流量Q(m3/s)"].to_numpy(float)
    Qs = res["Q"]
    metrics = {
        "DC": x.dc_coefficient(Qo, Qs), "RMSE": x.rmse(Qo, Qs),
        "peak_obs": float(Qo.max()), "peak_sim": float(Qs.max()),
        "peak_time_diff_h": float((Qs.argmax() - Qo.argmax()) * 6),
        "vol_rel_err_%": float((Qs.sum() - Qo.sum()) / Qo.sum() * 100),
        "reproducible": diff < 1e-9, "max_abs_diff": diff,
    }
    out = OUT_DIR / f"review_{fid}.csv"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"obs": Qo, "sim": Qs}).to_csv(out, index=False)
    return {**metrics, "export_csv": str(out)}

if __name__ == "__main__":
    print("== UC3 自测 ==")
    import param_service, forecast_service as fs
    param_service.seed_initial()
    r = fs.run_forecast("event3")
    rep = replay_and_compare(r["forecast_id"])
    print(rep)
    assert rep["reproducible"], "结果应可复现"
    print("[通过] UC3 自测")