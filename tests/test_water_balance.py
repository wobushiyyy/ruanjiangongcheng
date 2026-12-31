# -*- coding: utf-8 -*-
"""
水量平衡单元测试：
1. 无雨无蒸发 → 产流/蒸发/蓄水变化均为 0
2. 降雨产流过程 → P = R + E + ΔW（允许 5% 相对误差，兼容数值容错）
3. 特大暴雨 → 土壤蓄水不超 WM、自由水不超 SM，且水量平衡仍成立
"""
import sys
from pathlib import Path

# 把项目根目录加入搜索路径，保证能 import 根目录下的模块
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
import pytest

import xaj_model as x
from config import DATA, EVENTS_DIR, ENC


@pytest.fixture(scope="module")
def prm():
    # 参数文件在根目录优先，其次 data 下的初始参数
    params_path = ROOT / "params_changed.csv"
    if not params_path.exists():
        params_path = DATA / "params_initial.csv"
    return x.load_params(str(params_path))


@pytest.fixture(scope="module")
def event1_df():
    path = EVENTS_DIR / "event1.csv"
    return pd.read_csv(path, encoding=ENC)


def test_zero_rain_zero_evap(prm):
    """无雨无蒸发时，产流、蒸发、蓄水变化都为 0，水量平衡误差为 0"""
    P = np.zeros(10)
    EM = np.zeros(10)
    s0 = {"WU": 10.0, "WL": 20.0, "WD": 10.0, "S": 5.0,
          "QS": 0.0, "QI": 0.0, "QG": 0.0}
    res = x.simulate(P, EM, prm, s0)
    assert np.allclose(res["R"], 0.0, atol=1e-9)
    assert np.allclose(res["E"], 0.0, atol=1e-9)
    assert np.allclose(res["W"], 40.0, atol=1e-6)
    assert abs(res["balance_err"]) < 1e-6


def test_water_balance_event1(prm, event1_df):
    """用 event1 实际数据检验：P = R + E + ΔW，相对误差 < 5%"""
    P = event1_df["面雨量P(mm)"].astype(float).values
    EM = event1_df["蒸发皿EM(mm)"].astype(float).values
    s0 = {"WU": 20.0, "WL": 1.8, "WD": 0.0, "S": 25.0,
          "QS": 0.5, "QI": 3.0, "QG": 6.0}
    res = x.simulate(P, EM, prm, s0)
    P_sum = float(P.sum())
    E_sum = float(res["E"].sum())
    R_sum = float(res["R"].sum())
    W_start = s0["WU"] + s0["WL"] + s0["WD"]
    W_end = res["state_end"]["WU"] + res["state_end"]["WL"] + res["state_end"]["WD"]
    bal = P_sum - (R_sum + E_sum + (W_end - W_start))
    if P_sum > 0:
        rel = abs(bal) / P_sum
        assert rel < 0.05, f"水量平衡相对误差 {rel:.4%} 超过 5%"
    else:
        assert abs(bal) < 1e-6


def test_storm_capacity_and_balance(prm):
    """特大暴雨：W 不超 WM、S 不超 SM，且水量平衡成立"""
    P = np.full(5, 500.0)
    EM = np.zeros(5)
    s0 = {"WU": 15.0, "WL": 30.0, "WD": 15.0, "S": 10.0,
          "QS": 0.0, "QI": 0.0, "QG": 0.0}
    res = x.simulate(P, EM, prm, s0)
    WM = prm["WUM"] + prm["WLM"] + prm["WDM"]
    assert all(w <= WM + 1e-6 for w in res["W"]), "W 超过 WM"
    assert all(s <= prm["SM"] + 1e-6 for s in res["S"]), "S 超过 SM"
    rel = abs(res["balance_err"]) / max(float(P.sum()), 1e-9)
    assert rel < 0.05, f"暴雨水量平衡相对误差 {rel:.4%} 超过 5%"