import pandas as pd
import xaj_model as x
import matplotlib.pyplot as plt
plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False
# 读取参数
prm = x.load_params()

# 初始状态
s0 = {"WU": 15, "WL": 30, "WD": 15, "S": 10, "QS": 0, "QI": 0, "QG": 0}

# 用于率定的三场洪水
files = ["events/event1.csv"]
dc_list = []
rmse_list = []

for f in files:
    df = pd.read_csv(f)
    P = df["面雨量P(mm)"].values
    EM = df["蒸发皿EM(mm)"].values
    Qo = df["实测流量Q(m3/s)"].values

    res = x.simulate(P, EM, prm, s0)

    dc = x.dc_coefficient(Qo, res["Q"])
    rmse = x.rmse(Qo, res["Q"])
    bal = res.get("balance_err", float("nan"))

    # ---- 水量平衡校验：只提示，不中断 ----
    P_sum = float(P.sum())
    E_sum = float(res["E"].sum())
    R_sum = float(res["R"].sum())
    W_start = min(s0["WU"], prm["WUM"]) + min(s0["WL"], prm["WLM"]) + min(s0["WD"], prm["WDM"])
    W_end = res["state_end"]["WU"] + res["state_end"]["WL"] + res["state_end"]["WD"]
    dW = W_end - W_start
    bal_check = P_sum - (R_sum + E_sum + dW)
    # 相对误差阈值 1%（可按需调整）
    if P_sum != 0:
        rel_err = abs(bal_check) / P_sum
        status = "通过" if rel_err < 0.01 else "注意：相对误差偏大"
    else:
        status = "无降雨"

    print(f, "DC=", round(dc, 4), "RMSE=", round(rmse, 2),
          "BAL_ERR=", round(bal_check, 4), f"({status})")
    # ---- 流量误差统计 ----
    sim_Q = res["Q"]
    obs_peak = float(Qo.max())
    sim_peak = float(sim_Q.max())
    peak_idx_obs = int(Qo.argmax())
    peak_idx_sim = int(sim_Q.argmax())
    t_str = df["时间"].astype(str).values

    peak_err = sim_peak - obs_peak
    peak_rel = peak_err / obs_peak * 100 if obs_peak != 0 else float("nan")
    # 假设时段长 6h，总径流体积用 sum(Q)*dt
    dt_h = 6.0
    vol_obs = float(Qo.sum() * dt_h * 3600)
    vol_sim = float(sim_Q.sum() * dt_h * 3600)
    vol_rel = (vol_sim - vol_obs) / vol_obs * 100 if vol_obs != 0 else float("nan")
    peak_time_diff_h = (peak_idx_sim - peak_idx_obs) * dt_h

    print("\n===== 流量误差统计 =====")
    print("实测洪峰:", round(obs_peak, 2), "m³/s  时间:", t_str[peak_idx_obs])
    print("模拟洪峰:", round(sim_peak, 2), "m³/s  时间:", t_str[peak_idx_sim])
    print("洪峰误差:", round(peak_err, 2), "m³/s  相对:", round(peak_rel, 2), "%")
    print("峰现时差:", peak_time_diff_h, "小时 (正=模拟偏晚，负=偏早)")
    print("总径流体积 实测/模拟:", round(vol_obs, 1), "/", round(vol_sim, 1), "m³",
      "相对误差:", round(vol_rel, 2), "%")
    print("最大绝对误差:", round(float(abs(sim_Q - Qo).max()), 2), "m³/s")
    # ---- 过程线对比图 ----
    t = df["时间"].astype(str).values
    plt.figure(figsize=(10, 4))
    plt.plot(t, Qo, label="实测流量", color="black")
    plt.plot(t, res["Q"], label="模拟流量", color="red")
    plt.xlabel("时间")
    plt.ylabel("流量 (m³/s)")
    plt.title(f"{f} 过程线对比 DC={dc:.4f} RMSE={rmse:.2f}")
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.xticks(rotation=45)
    plt.tight_layout()
    out_png = f.split("/")[-1].replace(".csv", "_plot.png")
    plt.savefig(out_png, dpi=150)
    plt.show()

    dc_list.append(dc)
    rmse_list.append(rmse)

print("-" * 40)
print("平均 DC =", round(sum(dc_list) / len(dc_list), 4))
print("平均 RMSE =", round(sum(rmse_list) / len(rmse_list), 2))


# ======================================================
# 单元测试（断言：不通过直接报错）
# ======================================================
def run_unit_tests():
    print("\n开始单元测试...")

    # 1. 无雨无蒸发 → 所有输出为 0
    P0 = [0.0] * 5
    EM0 = [0.0] * 5
    s_zero = {"WU": 0.0, "WL": 0.0, "WD": 0.0, "S": 0.0, "QS": 0.0, "QI": 0.0, "QG": 0.0}
    res0 = x.simulate(P0, EM0, prm, s_zero)
    assert all(abs(v) < 1e-9 for v in res0["Q"]), "无雨无蒸发时流量应为0"
    assert all(abs(v) < 1e-9 for v in res0["E"]), "无雨无蒸发时蒸发应为0"
    assert all(abs(v) < 1e-9 for v in res0["R"]), "无雨无蒸发时产流应为0"
    print("  [通过] 1. 无雨无蒸发 → 所有输出为 0")

    # 2. 特大暴雨 → W 不超过 WM、S 不超过 SM
    P_big = [500.0] * 5
    EM_big = [0.0] * 5
    s_big = {"WU": 15.0, "WL": 30.0, "WD": 15.0, "S": 10.0, "QS": 0.0, "QI": 0.0, "QG": 0.0}
    res_big = x.simulate(P_big, EM_big, prm, s_big)
    WM = prm["WUM"] + prm["WLM"] + prm["WDM"]
    assert all(w <= WM + 1e-6 for w in res_big["W"]), "土壤蓄水 W 不应超过 WM"
    assert all(s <= prm["SM"] + 1e-6 for s in res_big["S"]), "自由水蓄量 S 不应超过 SM"
    print("  [通过] 2. 特大暴雨 → W ≤ WM, S ≤ SM")

    # 3. 单次脉冲 → 线性水库退水指数衰减
    # 给一个脉冲输入，后面全为 0，检查 Q 序列是否单调递减（指数衰减）
    rs_pulse = [0.0] * 10
    rs_pulse[0] = 10.0
    ri_pulse = [0.0] * 10
    rg_pulse = [0.0] * 10
    QS, QI, QG = x.route(rs_pulse, ri_pulse, rg_pulse, 0.0, 0.0, 0.0, prm)
    assert QS[0] > 0, "脉冲后首时段应有出流"
    for t in range(1, len(QS)):
        assert QS[t] <= QS[t - 1] + 1e-9, "线性水库退水应单调衰减"
    print("  [通过] 3. 单次脉冲 → 线性水库退水指数衰减")

    # 4. 单位线/线性水库汇流 → 总量守恒
    # 提示：线性水库在无限时间下总量守恒，有限时长内检验近似守恒
    n = 50
    rs = [0.0] * n
    rs[0] = 10.0
    ri = [0.0] * n
    rg = [0.0] * n
    QS, _, _ = x.route(rs, ri, rg, 0.0, 0.0, 0.0, prm)
    # 离散求和对应 ΣQS·Δt = ΣRS·U·Δt（Δt 在公式中可约掉，均以时段为单位）
    total_in = sum(rs) * x.U_CONV
    total_out = sum(QS)
    # 由于有限截断会有少量残余，给 5% 容差
    rel = abs(total_out - total_in) / max(total_in, 1e-9)
    assert rel < 0.05, f"线性水库汇流总量不守恒，相对误差={rel:.3f}"
    print(f"  [通过] 4. 单位线/线性水库汇流 → 总量守恒（相对误差 {rel:.4f}）")

    print("所有单元测试通过！")


if __name__ == "__main__":
    run_unit_tests()