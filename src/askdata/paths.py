"""各种文件放在哪。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config"
RAW = ROOT / "data" / "raw"
WAREHOUSE = ROOT / "data" / "warehouse.duckdb"
DAILY_FILE = ROOT / "data" / "daily.csv.gz"
RESULTS = ROOT / "results"
EVAL = ROOT / "eval"
