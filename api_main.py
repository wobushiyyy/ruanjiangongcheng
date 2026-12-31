# -*- coding: utf-8 -*-
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from db import init_db
import qc_service, param_service, forecast_service, signoff_service, review_service

app = FastAPI(title="青河流域洪水预报系统", version="2.0")

class ParamCreate(BaseModel):
    name: str
    params: dict
    note: str = ""

class ForecastReq(BaseModel):
    event_id: str
    param_set_id: int | None = None
    actor: str = "forecaster"

@app.on_event("startup")
def _boot():
    init_db()
    param_service.seed_initial()
    qc_service.ingest_all()

@app.post("/uc5/ingest")
def uc5_ingest():
    return {"msg": qc_service.ingest_all()}

@app.get("/uc4/param-sets")
def uc4_list():
    return param_service.list_sets()

@app.post("/uc4/param-sets")
def uc4_create(body: ParamCreate):
    return param_service.create_version(body.name, body.params, body.note)

@app.post("/uc4/param-sets/{pid}/activate")
def uc4_activate(pid: int):
    return {"ok": param_service.activate(pid)}

@app.post("/uc4/param-sets/{pid}/rollback")
def uc4_rollback(pid: int):
    return {"ok": param_service.rollback(pid)}

@app.post("/uc1/forecasts")
def uc1_forecast(body: ForecastReq):
    try:
        return forecast_service.run_forecast(body.event_id, body.param_set_id, body.actor)
    except Exception as e:
        raise HTTPException(400, str(e))

@app.post("/uc2/forecasts/{fid}/review")
def uc2_review(fid: int, actor: str = "chief"):
    signoff_service.review(fid, actor); return {"ok": True}

@app.post("/uc2/forecasts/{fid}/sign")
def uc2_sign(fid: int, actor: str = "chief"):
    signoff_service.sign(fid, actor); return {"ok": True}

@app.post("/uc2/forecasts/{fid}/publish")
def uc2_publish(fid: int, actor: str = "chief"):
    try:
        return signoff_service.publish(fid, actor)
    except PermissionError as e:
        raise HTTPException(409, str(e))

@app.get("/uc3/forecasts/{fid}/review")
def uc3_review(fid: int):
    return review_service.replay_and_compare(fid)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)