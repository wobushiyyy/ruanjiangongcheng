import sqlite3
from config import DB_PATH

DDL = """
CREATE TABLE IF NOT EXISTS events(
  id TEXT PRIMARY KEY, name TEXT, role TEXT,
  start_time TEXT, end_time TEXT, steps INTEGER,
  p_sum REAL, obs_peak REAL, obs_peak_idx INTEGER,
  state0_json TEXT, qc_json TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS qc_alerts(
  id INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT,
  rule TEXT, detail TEXT, level TEXT, created_at TEXT, resolved INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS param_sets(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT,
  version INTEGER, params_json TEXT, active INTEGER DEFAULT 0,
  created_at TEXT, note TEXT
);
CREATE TABLE IF NOT EXISTS forecasts(
  id INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT,
  param_set_id INTEGER, params_snapshot_json TEXT,
  input_snapshot_json TEXT, q_json TEXT, metrics_json TEXT,
  status TEXT DEFAULT 'draft',        -- draft/reviewed/signed/published
  signed_by TEXT, signed_at TEXT, published_at TEXT,
  created_at TEXT, elapsed_sec REAL
);
CREATE TABLE IF NOT EXISTS audit_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  actor TEXT, action TEXT, target TEXT, detail TEXT, created_at TEXT
);
"""
def init_db():
    con = sqlite3.connect(DB_PATH)
    con.executescript(DDL); con.commit(); return con