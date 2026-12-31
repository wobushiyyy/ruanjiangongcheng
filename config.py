from pathlib import Path
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
EVENTS_DIR = DATA / "events"
DB_PATH = DATA / "app.db"
ENC = "utf-8"
ALERT_LEVEL = 500.0     # 警戒流量
GUARANTEE_LEVEL = 900.0 # 保证流量
OUT_DIR=ROOT/"out"
PRODUCTS_DIR=ROOT/"products"