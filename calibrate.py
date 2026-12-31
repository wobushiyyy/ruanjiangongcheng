# -*- coding: utf-8 -*-
import csv
import re
import time
import pandas as pd
import xaj_model as x

PARAM_FILE = "params_changed.csv"
EVAL_FILES = ["events/event1.csv", "events/event2.csv", "events/event3.csv"]
STATE0 = {"WU": 15.0, "WL": 30.0, "WD": 15.0, "S": 10.0,
          "QS": 0.0, "QI": 0.0, "QG": 0.0}

STEP_RATIO = 0.05

ORDER = ["K", "WUM", "WLM", "WDM", "C", "B", "IM",
         "SM", "EX", "KI", "KG", "CS", "CI", "CG", "KE", "X"]


def parse_range(text):
    s = str(text).strip()
    s = s.replace("～", "~").replace("^", "~").replace("—", "~").replace("－", "~")
    parts = re.findall(r"-?\d+(?:\.\d+)?", s)
    if len(parts) < 2:
        raise ValueError(f"无法解析参考范围: {text!r}")
    lo, hi = float(parts[0]), float(parts[1])
    return min(lo, hi), max(lo, hi)


def read_csv_rows(path):
    with open(path, encoding="gb18030", newline="") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames
        rows = list(reader)
    return header, rows


def get_params_and_ranges(rows):
    prm, ranges = {}, {}
    for row in rows:
        name = row["参数"].strip()
        if name in ORDER:
            prm[name] = float(row["参数值"])
            ranges[name] = parse_range(row["参考范围"])
    missing = [k for k in ORDER if k not in prm]
    if missing:
        raise ValueError(f"缺少参数: {missing}")
    return prm, ranges


def save_csv_rows(path, header, rows, prm):
    for row in rows:
        name = row["参数"].strip()
        if name in prm:
            row["参数值"] = f"{prm[name]:.6g}"

    for attempt in range(5):
        try:
            with open(path, "w", encoding="gb18030", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=header)
                writer.writeheader()
                writer.writerows(rows)
            return
        except PermissionError:
            print(f"[警告] 文件被占用，重试 {attempt + 1}/5...", flush=True)
            time.sleep(1)
    raise PermissionError(f"无法写入 {path}，请关闭 WPS/Excel 后重试")


EVENTS = []
for f in EVAL_FILES:
    df = pd.read_csv(f)
    EVENTS.append((
        f,
        df["面雨量P(mm)"].to_numpy(float),
        df["蒸发皿EM(mm)"].to_numpy(float),
        df["实测流量Q(m3/s)"].to_numpy(float),
    ))


def evaluate(prm):
    dcs, rmses = [], []
    for _, P, EM, Qo in EVENTS:
        res = x.simulate(P, EM, prm, STATE0)
        dcs.append(x.dc_coefficient(Qo, res["Q"]))
        rmses.append(x.rmse(Qo, res["Q"]))
    return sum(dcs) / len(dcs), sum(rmses) / len(rmses)


def clip(v, lo, hi):
    return max(lo, min(hi, v))


def is_better(dc_new, rmse_new, best_dc, best_rmse):
    """
    DC 为主、RMSE 为次：
    1) DC 明显上升（>1e-5）且 RMSE 没有暴涨（不超过 +2%）→ 更好
    2) DC 基本持平（±1e-5 内）→ 看 RMSE 是否下降
    3) 其它情况 → 不更好
    """
    if dc_new > best_dc + 1e-5:
        if rmse_new <= best_rmse * 1.02:
            return True, "DC明显升且RMSE可控"
        else:
            return False, "DC升但RMSE涨太多"
    if abs(dc_new - best_dc) <= 1e-5:
        if rmse_new < best_rmse - 1e-6:
            return True, "DC持平但RMSE降"
        return False, "DC持平RMSE未降"
    return False, "DC下降"


def calibrate():
    header, rows = read_csv_rows(PARAM_FILE)
    prm, ranges = get_params_and_ranges(rows)

    best_dc, best_rmse = evaluate(prm)
    print(f"[初始] DC={best_dc:.4f}, RMSE={best_rmse:.2f}", flush=True)

    for name in ORDER:
        lo, hi = ranges[name]
        step = (hi - lo) * STEP_RATIO
        old_val = prm[name]
        improved = False

        # 正向
        cand_up = clip(old_val + step, lo, hi)
        if abs(cand_up - old_val) > 1e-12:
            prm[name] = cand_up
            dc_up, rmse_up = evaluate(prm)
            ok, reason = is_better(dc_up, rmse_up, best_dc, best_rmse)
            print(f"[试+] {name}: {old_val:.4g}->{cand_up:.4g} | DC={dc_up:.4f}, RMSE={rmse_up:.2f} | {reason}", flush=True)
            if ok:
                best_dc, best_rmse = dc_up, rmse_up
                print(f"[保留+] {name}: {old_val:.4g} -> {cand_up:.4g} (步长{step:.4g}) | DC={best_dc:.4f}, RMSE={best_rmse:.2f}", flush=True)
                save_csv_rows(PARAM_FILE, header, rows, prm)
                improved = True

        # 反向
        if not improved:
            cand_dn = clip(old_val - step, lo, hi)
            if abs(cand_dn - old_val) > 1e-12:
                prm[name] = cand_dn
                dc_dn, rmse_dn = evaluate(prm)
                ok, reason = is_better(dc_dn, rmse_dn, best_dc, best_rmse)
                print(f"[试-] {name}: {old_val:.4g}->{cand_dn:.4g} | DC={dc_dn:.4f}, RMSE={rmse_dn:.2f} | {reason}", flush=True)
                if ok:
                    best_dc, best_rmse = dc_dn, rmse_dn
                    print(f"[保留-] {name}: {old_val:.4g} -> {cand_dn:.4g} (步长{step:.4g}) | DC={best_dc:.4f}, RMSE={best_rmse:.2f}", flush=True)
                    save_csv_rows(PARAM_FILE, header, rows, prm)
                    improved = True

        if not improved:
            prm[name] = old_val
            print(f"[跳过] {name}: 保持 {old_val:.4g} | DC={best_dc:.4f}, RMSE={best_rmse:.2f}", flush=True)

    save_csv_rows(PARAM_FILE, header, rows, prm)
    print("-" * 40, flush=True)
    print(f"[完成] 最终 DC={best_dc:.4f}, RMSE={best_rmse:.2f}", flush=True)


if __name__ == "__main__":
    calibrate()