"""Esquema SQLite y conexión de Ruta MBA. Solo biblioteca estándar.

La base vive en ../data/ruta.db (relativo a este archivo). Se crea sola.
Patrón heredado de 16.-GMAT-Tutor/app/db.py: WAL, check_same_thread=False,
autocommit (isolation_level=None) y toda escritura bajo `_db_lock`.

Regla de oro: `content/*.json` es la fuente de verdad del contenido; esta base guarda
el estado del usuario y una copia sembrada del contenido. `seed.py` es idempotente y
nunca pisa lo que el usuario capturó.
"""
import os
import json
import sqlite3
import threading
import datetime as _dt

APP_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(APP_DIR)
DATA_DIR = os.path.join(ROOT, "data")
DB_PATH = os.path.join(DATA_DIR, "ruta.db")
CONTENT_DIR = os.path.join(ROOT, "content")

SCHEMA_VERSION = 2

# Una sola cerradura para todas las escrituras (el servidor es multihilo).
_db_lock = threading.RLock()

# Valores permitidos (se validan en Python; SQLite los refuerza con CHECK donde aplica).
DATE_SOURCES = ("oficial", "estimado")
VIAS = ("2027-r2", "2028-r1", "ambas")
FRENTES = ("gmat", "toefl", "ensayos", "recomendaciones", "sponsorship",
           "financiamiento", "documentos", "fisico", "ingles", "logistica")
APP_STATUSES = ("considerando", "aplicando", "enviada", "entrevista",
                "admitido", "rechazado", "descartada")
MILESTONE_STATUSES = ("pendiente", "hecho", "omitido")
TASK_STATUSES = ("pendiente", "hecha", "cancelada")

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

-- ---------- vías (tracks) ----------
-- Las dos ramas del plan. Solo una está activa; el gate la conmuta.
CREATE TABLE IF NOT EXISTS track (
  id TEXT PRIMARY KEY,                 -- 'via-2027-r2' | 'via-2028-r1'
  name TEXT NOT NULL,
  intake TEXT NOT NULL,                -- '2027-fall' | '2028-fall'
  round_key TEXT NOT NULL,             -- 'R2' | 'R1' : qué ronda de cada escuela usa esta vía
  active INTEGER NOT NULL DEFAULT 0,
  plan_start TEXT,                     -- ISO date: desde cuándo cuenta la deuda de horas
  hours_per_week REAL NOT NULL DEFAULT 13,
  notes TEXT
);

-- ---------- contenido sembrado desde content/schools.json ----------
CREATE TABLE IF NOT EXISTS school (
  id TEXT PRIMARY KEY,                 -- 'wharton', 'lbs', ...
  name TEXT NOT NULL,
  short_name TEXT,
  country TEXT NOT NULL,
  region TEXT NOT NULL,                -- 'us' | 'eu'
  city TEXT,
  duration_months INTEGER,             -- columna de primera clase (dos años vs un año)
  tuition_amount REAL,
  tuition_currency TEXT,
  tuition_note TEXT,
  living_cost_amount REAL,
  living_cost_currency TEXT,
  living_cost_note TEXT,
  toefl_policy TEXT,                   -- texto: requerido / waiver posible / condiciones
  toefl_waiver INTEGER,                -- 1 si hay waiver posible para su caso
  gmat_policy TEXT,
  website TEXT,
  admissions_url TEXT,
  fit_notes TEXT,
  json TEXT,                           -- el objeto completo de schools.json (becas, extras)
  seeded_at TEXT
);

CREATE TABLE IF NOT EXISTS round (
  id TEXT PRIMARY KEY,                 -- 'wharton-2027-r2'
  school_id TEXT NOT NULL REFERENCES school(id) ON DELETE CASCADE,
  intake TEXT NOT NULL,                -- '2027-fall' | '2028-jan' | ...
  round_key TEXT NOT NULL,             -- 'R1' | 'R2' | 'R3' | 'R4' | 'rolling'
  label TEXT,
  ord INTEGER NOT NULL DEFAULT 0,
  -- deadline con procedencia
  deadline_date TEXT NOT NULL,
  deadline_time TEXT,
  deadline_tz TEXT,
  deadline_source TEXT NOT NULL CHECK (deadline_source IN ('oficial','estimado')),
  deadline_basis TEXT,
  deadline_url TEXT,
  deadline_checked_on TEXT,
  -- decisión con procedencia (puede no existir)
  decision_date TEXT,
  decision_source TEXT CHECK (decision_source IS NULL OR decision_source IN ('oficial','estimado')),
  decision_basis TEXT,
  decision_url TEXT,
  decision_checked_on TEXT,
  notes TEXT,
  json TEXT,
  seeded_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_round_school ON round(school_id, ord);

-- plantillas de hito sembradas desde content/milestones.json
CREATE TABLE IF NOT EXISTS milestone (
  id TEXT PRIMARY KEY,                 -- 'gmat_examen_presentado'
  title TEXT NOT NULL,
  frente TEXT NOT NULL,
  via TEXT NOT NULL DEFAULT 'ambas',   -- '2027-r2' | '2028-r1' | 'ambas'
  anchor TEXT NOT NULL,                -- 'round_deadline' | 'milestone' | 'gate' | 'fixed'
  anchor_ref TEXT,                     -- id del hito/gate del que cuelga, o fecha fija ISO
  lead_days INTEGER NOT NULL DEFAULT 0,-- días antes del ancla
  critical INTEGER NOT NULL DEFAULT 0, -- 1 = candidato a ruta crítica
  evidence_key TEXT,                   -- si lo resuelve un adaptador (p.ej. 'gmat_diagnostico_hecho')
  description TEXT,
  ord INTEGER NOT NULL DEFAULT 0,
  -- estado del usuario (seed no lo pisa)
  status TEXT NOT NULL DEFAULT 'pendiente' CHECK (status IN ('pendiente','hecho','omitido')),
  done_at TEXT,
  done_source TEXT,                    -- 'manual' | 'gmat-tutor' | ...
  user_notes TEXT,
  json TEXT,
  seeded_at TEXT
);

-- ---------- estado del usuario ----------
CREATE TABLE IF NOT EXISTS application (
  id INTEGER PRIMARY KEY,
  school_id TEXT NOT NULL REFERENCES school(id),
  round_id TEXT REFERENCES round(id),
  status TEXT NOT NULL DEFAULT 'considerando'
    CHECK (status IN ('considerando','aplicando','enviada','entrevista','admitido','rechazado','descartada')),
  priority INTEGER,                    -- 1 = más alta
  essays_status TEXT,                  -- texto libre corto: 'sin empezar' | 'borrador' | 'final'
  recs_status TEXT,
  interview_status TEXT,
  docs_status TEXT,
  notes TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  UNIQUE (school_id)
);

CREATE TABLE IF NOT EXISTS task (
  id INTEGER PRIMARY KEY,
  title TEXT NOT NULL,
  frente TEXT,
  milestone_id TEXT REFERENCES milestone(id),
  school_id TEXT REFERENCES school(id),
  due_date TEXT,
  status TEXT NOT NULL DEFAULT 'pendiente' CHECK (status IN ('pendiente','hecha','cancelada')),
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  done_at TEXT,
  notes TEXT
);
CREATE INDEX IF NOT EXISTS idx_task_due ON task(status, due_date);

-- compuerta go/no-go: objeto de primera clase, forma exacta de PLAN.md
CREATE TABLE IF NOT EXISTS gate (
  id TEXT PRIMARY KEY,                 -- 'go-nogo-nov-2026'
  fecha_resolucion TEXT NOT NULL,
  condicion TEXT NOT NULL,             -- 'gmat_score_oficial >= umbral'
  umbral INTEGER,                      -- NULL hasta que exista diagnóstico
  rama_go TEXT NOT NULL REFERENCES track(id),
  rama_nogo TEXT NOT NULL REFERENCES track(id),
  resuelto_en TEXT,
  resultado TEXT CHECK (resultado IS NULL OR resultado IN ('go','no-go')),
  notes TEXT
);

-- horas: planeadas vs con evidencia. Las filas 'manual' NO cuentan como evidencia
-- salvo que sean una replanificación explícita (kind='replan').
CREATE TABLE IF NOT EXISTS hours_log (
  id INTEGER PRIMARY KEY,
  date TEXT NOT NULL,                  -- ISO date
  hours REAL NOT NULL,
  frente TEXT,
  kind TEXT NOT NULL DEFAULT 'evidence' CHECK (kind IN ('evidence','replan')),
  source TEXT NOT NULL,                -- 'gmat-tutor' | 'toefl-lab' | ... | 'replan'
  evidence_id INTEGER REFERENCES evidence(id),
  note TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS idx_hours_date ON hours_log(date);

-- evidencia cruda jalada de las otras apps (solo lectura allá, copia aquí)
CREATE TABLE IF NOT EXISTS evidence (
  id INTEGER PRIMARY KEY,
  source TEXT NOT NULL,                -- 'gmat-tutor'
  kind TEXT NOT NULL,                  -- 'attempt' | 'study_session' | 'journey_step'
  external_id TEXT NOT NULL,
  at TEXT,                             -- timestamp de origen
  minutes REAL,
  json TEXT,
  synced_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  UNIQUE (source, kind, external_id)
);

CREATE TABLE IF NOT EXISTS document (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  kind TEXT,                           -- 'titulo' | 'certificado' | 'pasaporte' | 'transcript' | 'cv' | ...
  status TEXT NOT NULL DEFAULT 'pendiente',
  required_by TEXT,                    -- ISO date
  obtained_at TEXT,
  location TEXT,
  school_id TEXT REFERENCES school(id),
  notes TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS setting (
  key TEXT PRIMARY KEY, value TEXT
);

-- ---------- fase 2: patrocinio y finanzas ----------
CREATE TABLE IF NOT EXISTS contact (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  role TEXT,                           -- 'socio' | 'ap' | 'manager' | 'colega-mba' | 'cliente' | 'externo'
  level TEXT,                          -- texto libre: Partner, AP, EM...
  org TEXT,                            -- McKinsey, SMNYL, ...
  project TEXT,                        -- en qué coincidieron
  relationship TEXT,                   -- texto corto
  sponsor_status TEXT NOT NULL DEFAULT 'sin contactar'
    CHECK (sponsor_status IN ('sin contactar','contactado','a favor','neutral','en contra','no aplica')),
  recommender INTEGER NOT NULL DEFAULT 0,   -- 1 = candidato a carta
  last_touch TEXT,                     -- ISO date
  next_step TEXT,
  next_step_date TEXT,
  notes TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS finance_item (
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL,                  -- 'ahorro' | 'patrocinio' | 'beca' | 'credito' | 'banca' | 'familia' | 'otro'
  name TEXT NOT NULL,
  amount REAL,
  currency TEXT DEFAULT 'MXN',
  status TEXT NOT NULL DEFAULT 'posible',   -- 'posible' | 'solicitado' | 'aprobado' | 'descartado' | 'disponible'
  requires_admission INTEGER NOT NULL DEFAULT 0,
  school_id TEXT REFERENCES school(id),
  deadline TEXT,                       -- ISO date o null
  source_url TEXT,
  notes TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

-- ---------- fase 3: historias, ensayos, entrevista ----------
CREATE TABLE IF NOT EXISTS story (
  id INTEGER PRIMARY KEY,
  title TEXT NOT NULL,
  situation TEXT, action TEXT, result TEXT, learning TEXT,
  themes TEXT,                         -- JSON array: leadership, failure, teamwork, impact, curiosity...
  sources TEXT,                        -- JSON array de rutas de la wiki
  year TEXT,
  status TEXT NOT NULL DEFAULT 'candidata',  -- 'candidata' | 'borrador' | 'lista'
  origin TEXT NOT NULL DEFAULT 'manual',     -- 'manual' | 'ia'
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS essay_draft (
  id INTEGER PRIMARY KEY,
  essay_id TEXT NOT NULL,              -- id en essays.json
  school_id TEXT,
  version INTEGER NOT NULL DEFAULT 1,
  text TEXT NOT NULL DEFAULT '',
  word_count INTEGER NOT NULL DEFAULT 0,
  feedback TEXT,                       -- último feedback de IA (markdown)
  feedback_at TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS idx_draft_essay ON essay_draft(essay_id, version);
CREATE TABLE IF NOT EXISTS interview_session (
  id INTEGER PRIMARY KEY,
  school_id TEXT,
  mode TEXT NOT NULL DEFAULT 'escrita',     -- 'escrita' | 'cronometrada'
  questions TEXT NOT NULL,             -- JSON array
  answers TEXT,                        -- JSON array
  feedback TEXT,
  started_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  finished_at TEXT
);
CREATE TABLE IF NOT EXISTS ai_call (
  id INTEGER PRIMARY KEY,
  at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  purpose TEXT, model TEXT, input_tokens INTEGER, output_tokens INTEGER, cost_usd REAL, ok INTEGER
);
"""

DEFAULT_SETTINGS = {
    "schema_version": str(SCHEMA_VERSION),
    "app_key": "ruta-mba",
    "port": "8120",
    "hours_per_week": "13",
    "gmat_db_path": os.path.join(os.path.dirname(ROOT), "16.-GMAT-Tutor", "data", "gmat.db"),
    "plan_start": "2026-08-19",
    "today_override": "",            # solo para pruebas del motor
    "sponsorship_target": "",        # nº de socios/APs a favor que considera masa crítica (lo fija él)
    "fx_usd_mxn": "", "fx_eur_mxn": "", "fx_gbp_mxn": "", "fx_chf_mxn": "",   # tipo de cambio capturado a mano
    "ai_budget_usd_month": "5.00",
    "ai_model": "claude-opus-5",
    "brain_dir": os.path.join(os.path.dirname(ROOT), "19.Second-brain"),
}

DEFAULT_TRACKS = [
    ("via-2027-r2", "Vía 2027 — Ronda 2", "2027-fall", "R2", 1, "2026-08-19"),
    ("via-2028-r1", "Vía 2028 — Ronda 1", "2028-fall", "R1", 0, "2026-08-19"),
]

DEFAULT_GATE = ("go-nogo-nov-2026", "2026-11-15", "gmat_score_oficial >= umbral",
                None, "via-2027-r2", "via-2028-r1")


def now_iso():
    return _dt.datetime.now().replace(microsecond=0).isoformat(sep=" ")


def today_iso():
    return _dt.date.today().isoformat()


def connect(path=None):
    path = path or DB_PATH
    os.makedirs(os.path.dirname(path), exist_ok=True)
    con = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA busy_timeout=5000")
    return con


MIGRATIONS = [
    # (tabla, columna, definición) — se agregan si faltan en bases creadas con un esquema anterior
]


def init_db(con):
    with _db_lock:
        con.executescript(SCHEMA)
        for table, col, ddl in MIGRATIONS:
            cols = [r["name"] for r in con.execute("PRAGMA table_info(%s)" % table)]
            if col not in cols:
                con.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, col, ddl))
        for k, v in DEFAULT_SETTINGS.items():
            con.execute("INSERT OR IGNORE INTO setting(key,value) VALUES(?,?)", (k, v))
        for tid, name, intake, rk, active, start in DEFAULT_TRACKS:
            con.execute(
                "INSERT OR IGNORE INTO track(id,name,intake,round_key,active,plan_start) VALUES(?,?,?,?,?,?)",
                (tid, name, intake, rk, active, start))
        con.execute(
            "INSERT OR IGNORE INTO gate(id,fecha_resolucion,condicion,umbral,rama_go,rama_nogo) "
            "VALUES(?,?,?,?,?,?)", DEFAULT_GATE)
        con.execute("PRAGMA user_version=%d" % SCHEMA_VERSION)
    return con


def init(path=None):
    """Crea la base (si no existe) y aplica el esquema. Devuelve la conexión."""
    return init_db(connect(path))


def integrity_check(con):
    return con.execute("PRAGMA integrity_check").fetchone()[0]


def get_setting(con, key, default=None):
    r = con.execute("SELECT value FROM setting WHERE key=?", (key,)).fetchone()
    return r["value"] if r else default


def set_setting(con, key, value):
    with _db_lock:
        con.execute(
            "INSERT INTO setting(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)))


def rows(cur):
    return [dict(r) for r in cur.fetchall()]


def row(cur):
    r = cur.fetchone()
    return dict(r) if r else None


def j(x):
    return json.dumps(x, ensure_ascii=False)


def uj(s, default=None):
    if s is None:
        return default
    try:
        return json.loads(s)
    except Exception:
        return default


TABLES = ("school", "round", "application", "milestone", "task", "gate", "track",
          "hours_log", "evidence", "document", "setting",
          "contact", "finance_item", "story", "essay_draft", "interview_session", "ai_call")


def counts(con):
    return {t: con.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0] for t in TABLES}


if __name__ == "__main__":
    c = init()
    print("db:", DB_PATH)
    print("integrity:", integrity_check(c))
    print("counts:", counts(c))
