"""SQLite persistence for the editable vehicle catalogue."""
import json
import sqlite3
from pathlib import Path
from vehicle_data import VEHICLES as SEED_VEHICLES

DB_PATH = Path(__file__).resolve().parent / "vehicle_matchmaker.db"


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with connect() as con:
        con.execute("CREATE TABLE IF NOT EXISTS vehicles (id TEXT PRIMARY KEY, data TEXT NOT NULL, updated_at TEXT DEFAULT CURRENT_TIMESTAMP)")
        count = con.execute("SELECT COUNT(*) FROM vehicles").fetchone()[0]
        if count == 0:
            con.executemany("INSERT INTO vehicles(id,data) VALUES (?,?)", [(v['id'], json.dumps(v, ensure_ascii=False)) for v in SEED_VEHICLES])


def all_vehicles():
    init_db()
    with connect() as con:
        rows = con.execute("SELECT data FROM vehicles ORDER BY id").fetchall()
    return [json.loads(r['data']) for r in rows]


def save_vehicle(v):
    required = ['id','make','model','category','price_min','price_max','price_status','fuels','transmissions','seats']
    missing = [k for k in required if k not in v or v[k] in (None, '', [])]
    if missing:
        raise ValueError('Missing required fields: ' + ', '.join(missing))
    if int(v['price_min']) < 0 or int(v['price_max']) < int(v['price_min']):
        raise ValueError('Please enter a valid price range.')
    v['id'] = str(v['id']).strip().lower().replace(' ', '-')
    with connect() as con:
        con.execute("INSERT INTO vehicles(id,data,updated_at) VALUES (?,?,CURRENT_TIMESTAMP) ON CONFLICT(id) DO UPDATE SET data=excluded.data, updated_at=CURRENT_TIMESTAMP", (v['id'], json.dumps(v, ensure_ascii=False)))


def delete_vehicle(vehicle_id):
    with connect() as con:
        con.execute("DELETE FROM vehicles WHERE id=?", (vehicle_id,))


def export_json():
    return json.dumps(all_vehicles(), ensure_ascii=False, indent=2)


def import_json(records):
    if not isinstance(records, list):
        raise ValueError('JSON must contain a list of vehicle objects.')
    for item in records:
        save_vehicle(item)
