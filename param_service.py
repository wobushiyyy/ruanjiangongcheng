# -*- coding: utf-8 -*-
import json, csv
from datetime import datetime
from config import DATA, ENC
from db import init_db

def seed_initial():
    con = init_db()
    if con.execute("SELECT count(*) FROM param_sets").fetchone()[0] > 0:
        con.close(); return
    prm = {}
    with open(DATA / "params_initial.csv", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            prm[row["参数"].strip()] = float(row["参数值"])
    con.execute("""INSERT INTO param_sets(name,version,params_json,active,created_at,note)
                   VALUES(?,?,?,?,?,?)""",
                ("initial", 1, json.dumps(prm), 1, datetime.now().isoformat(), "一期初始参数"))
    con.commit(); con.close()

def list_sets():
    con = init_db()
    rows = con.execute(
        "SELECT id,name,version,params_json,active,created_at,note FROM param_sets ORDER BY id").fetchall()
    con.close()
    return [{"id": r[0], "name": r[1], "version": r[2], "params": json.loads(r[3]),
             "active": bool(r[4]), "created_at": r[5], "note": r[6]} for r in rows]

def create_version(name, params: dict, note=""):
    con = init_db()
    v = con.execute("SELECT coalesce(max(version),0)+1 FROM param_sets WHERE name=?",
                    (name,)).fetchone()[0]
    con.execute("INSERT INTO param_sets(name,version,params_json,active,created_at,note) VALUES(?,?,?,?,?,?)",
                (name, v, json.dumps(params), 0, datetime.now().isoformat(), note))
    con.commit()
    pid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    con.close()
    return {"id": pid, "name": name, "version": v}

def activate(param_set_id: int):
    con = init_db()
    con.execute("UPDATE param_sets SET active=0")
    con.execute("UPDATE param_sets SET active=1 WHERE id=?", (param_set_id,))
    con.execute("INSERT INTO audit_log(actor,action,target,detail,created_at) VALUES(?,?,?,?,?)",
                ("admin", "activate", str(param_set_id), "param_set active",
                 datetime.now().isoformat()))
    con.commit(); con.close()
    return True

def rollback(param_set_id: int):
    return activate(param_set_id)

if __name__ == "__main__":
    print("== UC4 自测 ==")
    seed_initial()
    print("初始方案:", [s["name"] + f" v{s['version']}" for s in list_sets()])
    v2 = create_version("initial", {"K": 0.8, "WUM": 20.0}, "测试新增v2")
    print("新增v2:", v2)
    assert activate(v2["id"])
    sets = list_sets()
    print("激活后 active:", [(s["id"], s["version"], s["active"]) for s in sets])
    assert any(s["id"] == v2["id"] and s["active"] for s in sets)
    old = [s for s in sets if s["version"] == 1][0]
    rollback(old["id"])
    sets2 = list_sets()
    assert any(s["id"] == old["id"] and s["active"] for s in sets2)
    print("[通过] UC4 自测（版本化+激活+回滚）")