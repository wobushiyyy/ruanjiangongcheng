# -*- coding: utf-8 -*-
"""
回归测试：四场已知洪水重跑，比较基线 DC 与新 DC。
基线存放在 data/dc_baseline.json（若无则首次运行自动生成）。
任何一场 DC 相对基线下降超过 0.01，退出码 1；否则 0。
"""
import sys
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

import xaj_model as x
from config import DATA, EVENTS_DIR, ENC

BASELINE_FILE = DATA / "dc_baseline.json"
DROP_TOL = 0.01


def load_params():
    p1 = ROOT / "params_changed.csv"
    p2 = ROOT / "params_initial.csv"
    return x.load_params(str(p1 if p1.exists() else p2))


def load_index():
    idx = pd.read_csv(DATA / "events_index.csv", encoding=ENC)
    return idx


def run_event(event_id, row, prm):
    df = pd.read_csv(EVENTS_DIR / f"{event_id}.csv", encoding=ENC)
    P = df["面雨量P(mm)"].astype(float).values
    EM = df["蒸发皿EM(mm)"].astype(float).values
    Qo = df["实测流量Q(m3/s)"].astype(float).values
    s0 = {
        "WU": float(row["初始WU(mm)"]), "WL": float(row["初始WL(mm)"]),
        "WD": float(row["初始WD(mm)"]), "S": float(row["初始S(mm)"]),
        "QS": float(row["初始QS(m³/s)"]), "QI": float(row["初始QI(m³/s)"]),
        "QG": float(row["初始QG(m³/s)"]),
    }
    res = x.simulate(P, EM, prm, s0)
    dc = x.dc_coefficient(Qo, res["Q"])
    rmse = x.rmse(Qo, res["Q"])
    return float(dc), float(rmse)


def main():
    prm = load_params()
    idx = load_index()

    if BASELINE_FILE.exists():
        baseline = json.loads(BASELINE_FILE.read_text(encoding="utf-8"))
    else:
        baseline = None

    new_dc = {}
    for _, row in idx.iterrows():
        eid = row["场次编号"]
        dc, rmse = run_event(eid, row, prm)
        new_dc[eid] = dc
        print(f"{eid}: DC={dc:.4f}, RMSE={rmse:.2f}")

    if baseline is None:
        # 首次运行：写入基线，便于后续比较
        BASELINE_FILE.write_text(
            json.dumps(new_dc, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"[信息] 已生成基线文件 {BASELINE_FILE}")
        return 0

    failed = False
    for eid, dc in new_dc.items():
        base = float(baseline.get(eid, -1e9))
        drop = base - dc
        if drop > DROP_TOL:
            print(f"[失败] {eid}: 基线 DC={base:.4f}, 新 DC={dc:.4f}, 下降 {drop:.4f} > {DROP_TOL}")
            failed = True
        else:
            print(f"[通过] {eid}: 基线 DC={base:.4f}, 新 DC={dc:.4f}")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())