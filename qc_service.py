# -*- coding: utf-8 -*-
import sys
from pathlib import Path
# 将项目根目录（src 的上一级）加入搜索路径
sys.path.insert(0, str(Path(__file__).parent.resolve()))
import json
import pandas as pd
from datetime import datetime
from config import EVENTS_DIR, DATA, ENC, ALERT_LEVEL, GUARANTEE_LEVEL
from db import init_db
from data_validator import *   # 兼容你一期校验器；若函数名不同，改下面调用

REQUIRED = ["时间", "面雨量 P(mm)", "蒸发皿 EM(mm)", "实测流量 Q(m3/s)"]

def read_event(event_id: str):
    return pd.read_csv(EVENTS_DIR / f"{event_id}.csv", encoding=ENC)

def qc_event(event_id: str):
    df = read_event(event_id)
    issues = []
    miss = [c for c in REQUIRED if c not in df.columns]
    if miss:
        issues.append({"rule": "missing_col", "detail": f"缺列 {miss}", "level": "error"})
    if df.isna().any().any():
        issues.append({"rule": "nan", "detail": "存在空值", "level": "error"})
    for c in ["面雨量 P(mm)", "蒸发皿 EM(mm)", "实测流量 Q(m3/s)"]:
        if c in df.columns and (df[c] < 0).any():
            issues.append({"rule": "negative", "detail": f"{c} 出现负值", "level": "error"})
    if "时间" in df.columns:
        t = pd.to_datetime(df["时间"], errors="coerce")
        if t.isna().any() or not t.is_monotonic_increasing:
            issues.append({"rule": "time_order", "detail": "时间不可解析或非递增", "level": "error"})
    if "实测流量 Q(m3/s)" in df.columns:
        qmax = float(df["实测流量 Q(m3/s)"].max())
        if qmax >= GUARANTEE_LEVEL:
            issues.append({"rule": "guarantee", "detail": f"实测洪峰 {qmax:.1f} ≥ 保证流量", "level": "warn"})
        elif qmax >= ALERT_LEVEL:
            issues.append({"rule": "alert", "detail": f"实测洪峰 {qmax:.1f} ≥ 警戒流量", "level": "warn"})
    return {"event_id": event_id,
            "valid": not any(i["level"] == "error" for i in issues),
            "issues": issues}

def ingest_all():
    con = init_db()
    idx = pd.read_csv(DATA / "events_index.csv", encoding=ENC)
    for _, r in idx.iterrows():
        eid = r["场次编号"]
        rep = qc_event(eid)
        state0 = {
            "WU": float(r["初始WU(mm)"]), "WL": float(r["初始WL(mm)"]),
            "WD": float(r["初始WD(mm)"]), "S": float(r["初始S(mm)"]),
            "QS": float(r["初始QS(m³/s)"]), "QI": float(r["初始QI(m³/s)"]),
            "QG": float(r["初始QG(m³/s)"]),
        }
        con.execute("""INSERT OR REPLACE INTO events VALUES
          (?,?,?,?,?,?,?,?,?,?,?,?)""",
          (eid, eid, r["用途"], str(r["起始时间"]), str(r["结束时间"]),
           int(r["时段数"]), float(r["面雨量合计(mm)"]), float(r["实测洪峰(m³/s)"]),
           int(r["洪峰时段序号"]), json.dumps(state0, ensure_ascii=False),
           json.dumps(rep["issues"], ensure_ascii=False), datetime.now().isoformat()))
        con.execute("DELETE FROM qc_alerts WHERE event_id=?", (eid,))
        for it in rep["issues"]:
            con.execute("INSERT INTO qc_alerts(event_id,rule,detail,level,created_at) VALUES(?,?,?,?,?)",
                        (eid, it["rule"], it["detail"], it["level"], datetime.now().isoformat()))
    con.commit()
    con.close()
    return "ingested"

if __name__ == "__main__":
    print("== UC5 自测 ==")
    print("入库:", ingest_all())
    con = init_db()
    ev = con.execute("SELECT id,role,p_sum,obs_peak FROM events").fetchall()
    al = con.execute("SELECT event_id,rule,level FROM qc_alerts").fetchall()
    con.close()
    print("events:")
    for e in ev:
        print(" ", e)
    print("alerts 条数:", len(al))
    for a in al[:10]:
        print(" ", a)
    assert len(ev) == 4, "应入库4场事件"
    print("[通过] UC5 自测")