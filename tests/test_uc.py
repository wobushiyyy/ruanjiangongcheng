# -*- coding: utf-8 -*-
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import param_service, qc_service, forecast_service as fs, signoff_service, review_service

def test_uc5_ingest():
    assert qc_service.ingest_all() == "ingested"

def test_uc4_version_rollback():
    param_service.seed_initial()
    sets = param_service.list_sets()
    # 取一个完整参数方案作为基础，保证 16 个参数齐全
    base = dict(sets[0]["params"])
    base["K"] = 0.8
    v2 = param_service.create_version("initial", base, "test")
    param_service.activate(v2["id"])
    sets = param_service.list_sets()
    assert any(s["id"] == v2["id"] and s["active"] for s in sets)
    # 回滚到 v1，避免影响后续预报测试
    old = [s for s in sets if s["version"] == 1][0]
    param_service.rollback(old["id"])

def test_uc1_uc2_uc3_flow():
    param_service.seed_initial()
    r = fs.run_forecast("event1")
    fid = r["forecast_id"]
    assert r["elapsed_sec"] < 180
    signoff_service.review(fid); signoff_service.sign(fid)
    p = signoff_service.publish(fid)
    assert p["product_id"].startswith("QH-")
    rep = review_service.replay_and_compare(fid)
    assert rep["reproducible"]