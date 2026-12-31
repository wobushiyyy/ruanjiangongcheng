# -*- coding: utf-8 -*-
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import param_service, qc_service, forecast_service as fs, signoff_service, review_service

def test_uc5_ingest():
    assert qc_service.ingest_all() == "ingested"

def test_uc4_version_rollback():
    param_service.seed_initial()
    v2 = param_service.create_version("initial", {"K": 0.8}, "test")
    param_service.activate(v2["id"])
    sets = param_service.list_sets()
    assert any(s["id"] == v2["id"] and s["active"] for s in sets)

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