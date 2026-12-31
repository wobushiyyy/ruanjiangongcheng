# -*- coding: utf-8 -*-
import json, hashlib
from datetime import datetime
from db import init_db
from config import PRODUCTS_DIR
from domain import ALLOWED

def _trans(fid, target, actor, detail=""):
    con = init_db()
    cur = con.execute("SELECT status FROM forecasts WHERE id=?", (fid,)).fetchone()
    if not cur:
        con.close(); raise ValueError("预报不存在")
    now = cur[0]
    if target not in ALLOWED.get(now, set()):
        con.close(); raise PermissionError(f"非法状态迁移 {now} -> {target}")
    con.execute("UPDATE forecasts SET status=? WHERE id=?", (target, fid))
    if target == "signed":
        con.execute("UPDATE forecasts SET signed_by=?, signed_at=? WHERE id=?",
                    (actor, datetime.now().isoformat(), fid))
    if target == "published":
        con.execute("UPDATE forecasts SET published_at=? WHERE id=?",
                    (datetime.now().isoformat(), fid))
    con.execute("INSERT INTO audit_log(actor,action,target,detail,created_at) VALUES(?,?,?,?,?)",
                (actor, target, str(fid), detail, datetime.now().isoformat()))
    con.commit()
    con.close()

def review(fid, actor="chief"): _trans(fid, "reviewed", actor, "复核通过")
def sign(fid, actor="chief"):   _trans(fid, "signed", actor, "签发")

def publish(fid, actor="chief"):
    con = init_db()
    st = con.execute("SELECT status FROM forecasts WHERE id=?", (fid,)).fetchone()[0]
    con.close()
    if st != "signed":
        raise PermissionError("未签发，禁止发布")
    _trans(fid, "published", actor, "发布")
    con = init_db()
    row = con.execute("SELECT event_id,metrics_json,q_json,published_at FROM forecasts WHERE id=?",
                      (fid,)).fetchone()
    con.close()
    digest = hashlib.sha256(row[2].encode()).hexdigest()[:16]
    out = PRODUCTS_DIR / f"product_{fid}.json"
    PRODUCTS_DIR.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "product_id": f"QH-{fid:04d}", "event_id": row[0],
        "metrics": json.loads(row[1]), "published_at": row[3], "digest": digest
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"product_id": f"QH-{fid:04d}", "path": str(out)}

if __name__ == "__main__":
    print("== UC2 自测 ==")
    import forecast_service as fs
    r = fs.run_forecast("event2")
    fid = r["forecast_id"]
    try:
        publish(fid)
        raise AssertionError("未签发应禁止发布")
    except PermissionError as e:
        print("拦截成功:", e)
    review(fid); sign(fid)
    p = publish(fid)
    print("产品:", p)
    assert p["product_id"].startswith("QH-")
    print("[通过] UC2 自测")