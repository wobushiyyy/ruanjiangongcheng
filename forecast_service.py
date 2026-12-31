# -*- coding: utf-8 -*-
import json, time
import numpy as np
import pandas as pd
from datetime import datetime
from config import EVENTS_DIR, ENC, OUT_DIR
from db import init_db
import xaj_model as x

def run_forecast(event_id: str, param_set_id=None, actor="forecaster"):
    t0 = time.time()
    con = init_db()
    if param_set_id is None:
        r = con.execute("SELECT id,params_json FROM param_sets WHERE active=1").fetchone()
    else:
        r = con.execute("SELECT id,params_json FROM param_sets WHERE id=?", (param_set_id,)).fetchone()
    if not r:
        con.close(); raise ValueError("无可用参数方案，请先执行 UC4 初始化")
    pid, params_json = r[0], r[1]
    prm = json.loads(params_json)
    ev = con.execute("SELECT state0_json FROM events WHERE id=?", (event_id,)).fetchone()
    if not ev:
        con.close(); raise ValueError("事件未入库，请先执行 UC5")
    state0 = json.loads(ev[0])
    df = pd.read_csv(EVENTS_DIR / f"{event_id}.csv", encoding=ENC)
    P = df["面雨量P(mm)"].to_numpy(float)
    EM = df["蒸发皿EM(mm)"].to_numpy(float)
    Qo = df["实测流量Q(m3/s)"].to_numpy(float)

    res = x.simulate(P, EM, prm, state0)
    Q = res["Q"].tolist()
    dc = x.dc_coefficient(Qo, res["Q"])
    rmse = x.rmse(Qo, res["Q"])
    elapsed = time.time() - t0

    snapshot = {"P": P.tolist(), "EM": EM.tolist(), "state0": state0,
                "event_id": event_id, "param_set_id": pid, "params": prm}
    con.execute("""INSERT INTO forecasts
      (event_id,param_set_id,params_snapshot_json,input_snapshot_json,q_json,metrics_json,
       status,created_at,elapsed_sec)
      VALUES(?,?,?,?,?,?,?,?,?)""",
      (event_id, pid, params_json, json.dumps(snapshot, ensure_ascii=False),
       json.dumps(Q), json.dumps({"DC": dc, "RMSE": rmse,
                                  "balance_err": res.get("balance_err")}),
       "draft", datetime.now().isoformat(), elapsed))
    fid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    con.execute("INSERT INTO audit_log(actor,action,target,detail,created_at) VALUES(?,?,?,?,?)",
                (actor, "forecast", str(fid), f"event={event_id},param_set={pid}",
                 datetime.now().isoformat()))
    con.commit()
    con.close()
    return {"forecast_id": fid, "DC": dc, "RMSE": rmse,
            "elapsed_sec": elapsed, "Q": Q}

if __name__ == "__main__":
    print("== UC1 自测 ==")
    import param_service
    param_service.seed_initial()
    r = run_forecast("event1")
    print(f"forecast_id={r['forecast_id']} DC={r['DC']:.4f} RMSE={r['RMSE']:.2f} "
          f"elapsed={r['elapsed_sec']:.2f}s")
    assert r["elapsed_sec"] < 180, "UC1 验收：3min内出结果"
    print("[通过] UC1 自测")