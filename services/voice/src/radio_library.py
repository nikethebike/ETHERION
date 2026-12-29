"""Local library of last played stations and favourites."""
import json
import sqlite3
import time
from contextlib import closing


def library(path, action="", item=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS station
                    (id TEXT PRIMARY KEY, payload TEXT, favorite INTEGER DEFAULT 0, played INTEGER DEFAULT 0)""")
        if action == "clear":
            db.execute("UPDATE station SET played=0")
        elif item:
            db.execute("""INSERT INTO station(id,payload) VALUES(?,?)
                          ON CONFLICT(id) DO UPDATE SET payload=excluded.payload""",
                       (item["id"], json.dumps(item)))
            if action == "played":
                db.execute("UPDATE station SET played=? WHERE id=?", (time.time_ns(), item["id"]))
                db.execute("UPDATE station SET played=0 WHERE id IN (SELECT id FROM station ORDER BY played DESC LIMIT -1 OFFSET 100)")
            else:
                db.execute("UPDATE station SET favorite=? WHERE id=?", (action == "add", item["id"]))
        db.execute("DELETE FROM station WHERE favorite=0 AND played=0")
        rows = db.execute("SELECT payload,favorite,played FROM station ORDER BY played DESC").fetchall()
        return [(json.loads(payload), bool(favorite), played//1000000) for payload, favorite, played in rows]
