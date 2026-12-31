# -*- coding: utf-8 -*-
"""标准库 HTTP 接口层，不依赖 FastAPI/Pydantic，替代 api_main.py"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

from db import init_db
import qc_service, param_service, forecast_service, signoff_service, review_service

# 启动时初始化
init_db()
param_service.seed_initial()
qc_service.ingest_all()

class Handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        n = int(self.headers.get("Content-Length", 0) or 0)
        if n <= 0:
            return {}
        return json.loads(self.rfile.read(n).decode("utf-8"))

    def do_GET(self):
        u = urlparse(self.path)
        path = u.path
        try:
            if path == "/":
                return self._send(200, {"msg": "青河流域洪水预报系统 API", "docs": "/endpoints"})
            if path == "/endpoints":
                return self._send(200, {
                    "UC5": "POST /uc5/ingest",
                    "UC4": ["GET /uc4/param-sets", "POST /uc4/param-sets",
                            "POST /uc4/param-sets/{pid}/activate",
                            "POST /uc4/param-sets/{pid}/rollback"],
                    "UC1": "POST /uc1/forecasts",
                    "UC2": ["POST /uc2/forecasts/{fid}/review",
                            "POST /uc2/forecasts/{fid}/sign",
                            "POST /uc2/forecasts/{fid}/publish"],
                    "UC3": "GET /uc3/forecasts/{fid}/review"
                })
            if path == "/uc4/param-sets":
                return self._send(200, param_service.list_sets())
            if path.startswith("/uc3/forecasts/") and path.endswith("/review"):
                fid = int(path.split("/")[3])
                return self._send(200, review_service.replay_and_compare(fid))
            return self._send(404, {"error": "not found"})
        except Exception as e:
            return self._send(400, {"error": str(e)})

    def do_POST(self):
        u = urlparse(self.path)
        path = u.path
        body = self._read_json()
        try:
            if path == "/uc5/ingest":
                return self._send(200, {"msg": qc_service.ingest_all()})
            if path == "/uc4/param-sets":
                return self._send(200, param_service.create_version(
                    body.get("name", "initial"), body.get("params", {}), body.get("note", "")))
            if path.startswith("/uc4/param-sets/") and path.endswith("/activate"):
                pid = int(path.split("/")[3])
                return self._send(200, {"ok": param_service.activate(pid)})
            if path.startswith("/uc4/param-sets/") and path.endswith("/rollback"):
                pid = int(path.split("/")[3])
                return self._send(200, {"ok": param_service.rollback(pid)})
            if path == "/uc1/forecasts":
                return self._send(200, forecast_service.run_forecast(
                    body.get("event_id", "event1"),
                    body.get("param_set_id"),
                    body.get("actor", "forecaster")))
            if path.startswith("/uc2/forecasts/"):
                parts = path.split("/")
                fid = int(parts[3]); action = parts[4]
                actor = body.get("actor", "chief")
                if action == "review":
                    signoff_service.review(fid, actor); return self._send(200, {"ok": True})
                if action == "sign":
                    signoff_service.sign(fid, actor); return self._send(200, {"ok": True})
                if action == "publish":
                    try:
                        return self._send(200, signoff_service.publish(fid, actor))
                    except PermissionError as e:
                        return self._send(409, {"error": str(e)})
            return self._send(404, {"error": "not found"})
        except PermissionError as e:
            return self._send(409, {"error": str(e)})
        except Exception as e:
            return self._send(400, {"error": str(e)})

if __name__ == "__main__":
    print("== 接口层自测（跑完退出）==")
    print("1) UC5 入库:", qc_service.ingest_all())
    print("2) UC4 方案数:", len(param_service.list_sets()))
    r = forecast_service.run_forecast("event1")
    fid = r["forecast_id"]
    print(f"3) UC1 预报: fid={fid}, DC={r['DC']:.4f}, 耗时={r['elapsed_sec']:.2f}s")
    signoff_service.review(fid); signoff_service.sign(fid)
    prod = signoff_service.publish(fid)
    print("4) UC2 签发发布:", prod)
    rep = review_service.replay_and_compare(fid)
    print("5) UC3 复盘: reproducible=", rep["reproducible"], "DC=", round(rep["DC"], 4))
    print("[完成] 接口层自测结束，已退出")