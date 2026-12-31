# -*- coding: utf-8 -*-
import csv
import re
import pandas as pd
import matplotlib.pyplot as plt
import xaj_model as x

PARAM_FILE = "params_changed.csv"
EVAL_FILES = ["events/event1.csv", "events/event2.csv", "events/event3.csv", "events/event4.csv"]
STATE0 = {"WU": 15.0, "WL": 30.0, "WD": 15.0, "S": 10.0,
          "QS": 0.0, "QI": 0.0, "QG": 0.0}
STEP_RATIO = 0.05

ORDER = ["K", "WUM", "WLM", "WDM", "C", "B", "IM",
         "SM", "EX", "KI", "KG", "CS", "CI", "CG", "KE", "X"]

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False


def parse_range(text):
    s = str(text).strip().replace("～", "~").replace("^", "~").replace("—", "~").replace("－", "~")
    parts = re.findall(r"-?\d+(?:\.\d+)?", s)
    lo, hi = float(parts[0]), float(parts[1])
    return min(lo, hi), max(lo, hi)


def read_params_and_ranges(path):
    prm, ranges = {}, {}
    with open(path, encoding="gb18030", newline="") as f:
        for row in csv.DictReader(f):
            name = row["参数"].strip()
            if name in ORDER:
                prm[name] = float(row["参数值"])
                ranges[name] = parse_range(row["参考范围"])
    return prm, ranges


EVENTS = []
for f in EVAL_FILES:
    df = pd.read_csv(f)
    EVENTS.append((
        df["面雨量P(mm)"].to_numpy(float),
        df["蒸发皿EM(mm)"].to_numpy(float),
        df["实测流量Q(m3/s)"].to_numpy(float),
    ))


def evaluate(prm):
    dcs, rmses = [], []
    for P, EM, Qo in EVENTS:
        res = x.simulate(P, EM, prm, STATE0)
        dcs.append(x.dc_coefficient(Qo, res["Q"]))
        rmses.append(x.rmse(Qo, res["Q"]))
    return sum(dcs) / len(dcs), sum(rmses) / len(rmses)


def clip(v, lo, hi):
    return max(lo, min(hi, v))


def draw_barh(scores, xlabel, title, out_png):
    items = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    names = [k for k, _ in items]
    vals = [v for _, v in items]

    fig, ax = plt.subplots(figsize=(8, 6))
    bars = ax.barh(names, vals, color="tab:blue", alpha=0.8)
    ax.invert_yaxis()
    ax.set_xlabel(xlabel)
    ax.set_title(title)
    ax.grid(True, axis="x", alpha=0.3)

    for bar, val in zip(bars, vals):
        ax.text(val + max(vals) * 0.01 if max(vals) > 0 else 0.001,
                bar.get_y() + bar.get_height() / 2,
                f"{val:.4f}", va="center", fontsize=8)

    plt.tight_layout()
    plt.savefig(out_png, dpi=150)
    print("已保存:", out_png)
    plt.show()


def main():
    base_prm, ranges = read_params_and_ranges(PARAM_FILE)
    base_dc, base_rmse = evaluate(base_prm)
    print(f"基准 DC={base_dc:.4f}, RMSE={base_rmse:.2f}")

    sens_dc = {}
    sens_rmse = {}
    for name in ORDER:
        lo, hi = ranges[name]
        step = (hi - lo) * STEP_RATIO
        base = base_prm[name]
        vals = [
            clip(base + step, lo, hi),
            clip(base - step, lo, hi),
            clip(base + 2 * step, lo, hi),
            clip(base - 2 * step, lo, hi),
        ]
        dc_diffs, rmse_diffs = [], []
        for v in vals:
            prm = dict(base_prm)
            prm[name] = v
            dc, rmse = evaluate(prm)
            dc_diffs.append(abs(dc - base_dc))
            rmse_diffs.append(abs(rmse - base_rmse))
        sens_dc[name] = sum(dc_diffs) / len(dc_diffs)
        sens_rmse[name] = sum(rmse_diffs) / len(rmse_diffs)
        print(f"{name:4s}: 步长={step:.4g}  平均|ΔDC|={sens_dc[name]:.6f}  平均|ΔRMSE|={sens_rmse[name]:.4f}")

    draw_barh(sens_dc, "DC 平均绝对变化量", "参数敏感性分析（DC）", "sensitivity_dc.png")
    draw_barh(sens_rmse, "RMSE 平均绝对变化量", "参数敏感性分析（RMSE）", "sensitivity_rmse.png")


if __name__ == "__main__":
    main()