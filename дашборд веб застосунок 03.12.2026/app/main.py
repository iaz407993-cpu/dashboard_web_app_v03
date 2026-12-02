"""Варіант № 03. Завдання 4. Дашборд «Моніторинг подій навчальних серверів».

Бекенд: Python / FastAPI.  БД: PostgreSQL (основна) або SQLite events.db (резервна).
Запуск: python start.py   (або run.bat)   ->   http://127.0.0.1:8000/
"""
import os
import random
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
except ImportError:          # драйвер не встановлено — працюємо з SQLite
    psycopg2 = None

BASE = Path(__file__).resolve().parent
STATIC = BASE / "static"
SQLITE_PATH = BASE / "events.db"

# Режим БД: auto (PostgreSQL, якщо доступний, інакше SQLite) | postgres | sqlite
DB_MODE = os.getenv("DB_MODE", "auto").lower()
PG = dict(
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "5432")),
    dbname=os.getenv("DB_NAME", "server_monitoring"),
    user=os.getenv("DB_USER", "postgres"),
    password=os.getenv("DB_PASSWORD", "postgres"),
)

# ---------------------------------------------------------------- тестові дані
EVENT_TYPES = ["Вхід користувача", "Помилка застосунку", "Перевантаження CPU",
               "Резервне копіювання", "Спроба несанкціонованого доступу"]
SERVERS = ["srv-edu-01", "srv-edu-02", "srv-edu-03", "srv-edu-04", "srv-edu-05"]


def synthetic_events(count=60, seed=3):
    """Детерміновані синтетичні події: (server_name, severity, event_time, type_id)."""
    rnd = random.Random(seed)
    sev_range = {1: (1, 2), 2: (2, 4), 3: (3, 5), 4: (1, 2), 5: (4, 5)}
    rows = []
    for _ in range(count):
        t = rnd.choices([1, 2, 3, 4, 5], [30, 25, 18, 12, 10])[0]
        rows.append((
            rnd.choices(SERVERS, [30, 25, 20, 15, 10])[0],
            rnd.randint(*sev_range[t]),
            f"2026-12-0{rnd.choice([1, 2])} {rnd.randint(0, 23):02d}:{rnd.randint(0, 59):02d}:00",
            t,
        ))
    return sorted(rows, key=lambda r: r[2])


SCHEMA = {
    "postgres": """
        CREATE TABLE IF NOT EXISTS event_types (
            id   SERIAL PRIMARY KEY,
            name VARCHAR(100) NOT NULL UNIQUE);
        CREATE TABLE IF NOT EXISTS server_events (
            id          SERIAL PRIMARY KEY,
            server_name VARCHAR(100) NOT NULL,
            severity    INTEGER NOT NULL CHECK (severity BETWEEN 1 AND 5),
            event_time  TIMESTAMP NOT NULL,
            type_id     INTEGER NOT NULL REFERENCES event_types(id));""",
    "sqlite": """
        CREATE TABLE IF NOT EXISTS event_types (
            id   INTEGER PRIMARY KEY AUTOINCREMENT,
            name VARCHAR(100) NOT NULL UNIQUE);
        CREATE TABLE IF NOT EXISTS server_events (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            server_name VARCHAR(100) NOT NULL,
            severity    INTEGER NOT NULL CHECK (severity BETWEEN 1 AND 5),
            event_time  TIMESTAMP NOT NULL,
            type_id     INTEGER NOT NULL REFERENCES event_types(id));""",
}
HOUR_EXPR = {
    "postgres": "CAST(EXTRACT(HOUR FROM se.event_time) AS INTEGER)",
    "sqlite": "CAST(strftime('%H', se.event_time) AS INTEGER)",
}


# ---------------------------------------------------------------- підключення
def _pg_available():
    if psycopg2 is None:
        print("[DB] psycopg2 не встановлено")
        return False
    try:
        psycopg2.connect(connect_timeout=3, **PG).close()
        return True
    except Exception as exc:
        print(f"[DB] PostgreSQL недоступний: {str(exc).strip()[:120]}")
        return False


if DB_MODE == "sqlite":
    ENGINE = "sqlite"
elif DB_MODE == "postgres":
    if not _pg_available():
        raise RuntimeError("DB_MODE=postgres, але PostgreSQL недоступний — перевірте параметри DB_*")
    ENGINE = "postgres"
else:
    ENGINE = "postgres" if _pg_available() else "sqlite"
print(f"[DB] Використовується: {'PostgreSQL ' + PG['dbname'] if ENGINE == 'postgres' else 'SQLite ' + SQLITE_PATH.name}")


def connect():
    if ENGINE == "postgres":
        return psycopg2.connect(**PG)
    conn = sqlite3.connect(SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def run(sql, params=()):
    """Виконує параметризований SQL (%s) у будь-якій із двох БД і повертає список dict."""
    if ENGINE == "sqlite":
        sql = sql.replace("%s", "?")
    conn = connect()
    try:
        cur = conn.cursor(cursor_factory=RealDictCursor) if ENGINE == "postgres" else conn.cursor()
        cur.execute(sql, params)
        rows = [dict(r) for r in cur.fetchall()] if cur.description else []
        conn.commit()
        return rows
    finally:
        conn.close()


def init_db():
    """Створює таблиці й заповнює їх тестовими даними, якщо БД порожня."""
    conn = connect()
    try:
        cur = conn.cursor()
        if ENGINE == "sqlite":
            cur.executescript(SCHEMA["sqlite"])
        else:
            cur.execute(SCHEMA["postgres"])
        cur.execute("SELECT COUNT(*) FROM event_types")
        if cur.fetchone()[0] == 0:
            ph = "?" if ENGINE == "sqlite" else "%s"
            cur.executemany(f"INSERT INTO event_types (name) VALUES ({ph})", [(t,) for t in EVENT_TYPES])
            cur.executemany(
                f"INSERT INTO server_events (server_name, severity, event_time, type_id) "
                f"VALUES ({ph}, {ph}, {ph}, {ph})", synthetic_events())
            print("[DB] Таблиці заповнено тестовими даними")
        conn.commit()
    finally:
        conn.close()


init_db()

# ---------------------------------------------------------------- API
app = FastAPI(title="Моніторинг подій навчальних серверів", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def build_filter(server, type_id, min_severity):
    parts, params = [], []
    if server:
        parts.append("se.server_name = %s"); params.append(server)
    if type_id:
        parts.append("se.type_id = %s"); params.append(type_id)
    if min_severity:
        parts.append("se.severity >= %s"); params.append(min_severity)
    return ("WHERE " + " AND ".join(parts)) if parts else "", params


def iso(value):
    return value.isoformat() if isinstance(value, datetime) else str(value).replace(" ", "T")


@app.get("/api/health")
def health():
    return {"status": "ok", "engine": "PostgreSQL" if ENGINE == "postgres" else "SQLite"}


@app.get("/api/types")
def get_types():
    return run("SELECT id, name FROM event_types ORDER BY id")


@app.get("/api/servers")
def get_servers():
    return [r["server_name"] for r in run(
        "SELECT DISTINCT server_name FROM server_events ORDER BY server_name")]


@app.get("/api/events")
def get_events(server: Optional[str] = None, type_id: Optional[int] = None,
               min_severity: Optional[int] = Query(None, ge=1, le=5),
               limit: int = Query(15, ge=1, le=1000)):
    where, params = build_filter(server, type_id, min_severity)
    rows = run(f"""
        SELECT se.id, se.server_name, se.severity, se.event_time, et.name AS type_name
        FROM server_events se JOIN event_types et ON et.id = se.type_id
        {where} ORDER BY se.event_time DESC, se.id DESC LIMIT %s""", (*params, limit))
    for r in rows:
        r["event_time"] = iso(r["event_time"])
    return rows


class EventIn(BaseModel):
    server_name: str = Field(min_length=1, max_length=100)
    severity: int = Field(ge=1, le=5)
    type_id: int


@app.post("/api/events", status_code=201)
def add_event(ev: EventIn):
    if not run("SELECT id FROM event_types WHERE id = %s", (ev.type_id,)):
        raise HTTPException(400, "Невідомий тип події")
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return run("""INSERT INTO server_events (server_name, severity, event_time, type_id)
                  VALUES (%s, %s, %s, %s) RETURNING id""",
               (ev.server_name.strip(), ev.severity, now, ev.type_id))[0]


@app.delete("/api/events/{event_id}")
def delete_event(event_id: int):
    if not run("DELETE FROM server_events WHERE id = %s RETURNING id", (event_id,)):
        raise HTTPException(404, "Подію не знайдено")
    return {"deleted": event_id}


@app.get("/api/stats")
def get_stats(server: Optional[str] = None, type_id: Optional[int] = None,
              min_severity: Optional[int] = Query(None, ge=1, le=5)):
    where, p = build_filter(server, type_id, min_severity)
    base = f"FROM server_events se JOIN event_types et ON et.id = se.type_id {where}"
    crit = "SUM(CASE WHEN se.severity >= 4 THEN 1 ELSE 0 END)"

    kpi = run(f"""SELECT COUNT(*) AS total, {crit} AS critical,
                         COUNT(DISTINCT se.server_name) AS servers,
                         AVG(se.severity) AS avg_severity {base}""", p)[0]
    by_type = run(f"SELECT et.name AS label, COUNT(*) AS value {base} "
                  f"GROUP BY et.name ORDER BY value DESC", p)
    sev = {r["label"]: r["value"] for r in run(
        f"SELECT se.severity AS label, COUNT(*) AS value {base} GROUP BY se.severity", p)}
    hours = {int(r["label"]): r["value"] for r in run(
        f"SELECT {HOUR_EXPR[ENGINE]} AS label, COUNT(*) AS value {base} GROUP BY 1", p)}
    by_server = run(f"""SELECT se.server_name AS label, COUNT(*) AS value, {crit} AS critical
                        {base} GROUP BY se.server_name ORDER BY value DESC""", p)

    return {
        "kpi": {
            "total": kpi["total"],
            "critical": int(kpi["critical"] or 0),
            "servers": kpi["servers"],
            "avg_severity": round(float(kpi["avg_severity"] or 0), 1),
        },
        "by_type": by_type,
        "by_severity": [{"label": s, "value": sev.get(s, 0)} for s in range(1, 6)],
        "by_hour": [{"label": h, "value": hours.get(h, 0)} for h in range(24)],
        "by_server": [{**r, "critical": int(r["critical"] or 0)} for r in by_server],
    }


# ---------------------------------------------------------------- сторінки
@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/brandbook")
def brandbook():
    return FileResponse(STATIC / "brandbook.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
