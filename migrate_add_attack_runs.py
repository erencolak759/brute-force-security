"""
Migration: attack_runs ve attack_run_events tablolarını oluştur,
login_attempts tablosuna attack_run_id ve attack_thread_id kolonlarını ekle.

Kullanım:
    python migrate_add_attack_runs.py
"""

import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(__file__), 'instance', 'app.db')


ATTACK_RUNS_SQL = """
CREATE TABLE IF NOT EXISTS attack_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    script_name TEXT NOT NULL,
    username TEXT NOT NULL,
    target_url TEXT NOT NULL,
    wordlist_path TEXT NOT NULL,
    wordlist_size INTEGER NOT NULL DEFAULT 0,
    thread_count INTEGER NOT NULL DEFAULT 1,
    delay_seconds REAL NOT NULL DEFAULT 0.0,
    security_mode TEXT NOT NULL DEFAULT 'unknown',
    rate_limiting INTEGER NOT NULL DEFAULT 0,
    captcha INTEGER NOT NULL DEFAULT 0,
    account_lockout INTEGER NOT NULL DEFAULT 0,
    ip_blacklist INTEGER NOT NULL DEFAULT 0,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    duration_seconds REAL NOT NULL DEFAULT 0.0,
    outcome TEXT NOT NULL DEFAULT 'aborted',
    found_password TEXT,
    total_attempts INTEGER NOT NULL DEFAULT 0,
    success_count INTEGER NOT NULL DEFAULT 0,
    blocked_count INTEGER NOT NULL DEFAULT 0,
    rate_limited_count INTEGER NOT NULL DEFAULT 0,
    forbidden_count INTEGER NOT NULL DEFAULT 0,
    error_count INTEGER NOT NULL DEFAULT 0
)
"""

ATTACK_RUN_EVENTS_SQL = """
CREATE TABLE IF NOT EXISTS attack_run_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    attack_run_id INTEGER NOT NULL,
    attempt_no INTEGER NOT NULL,
    thread_id INTEGER NOT NULL DEFAULT 1,
    password TEXT NOT NULL,
    status_code INTEGER NOT NULL DEFAULT 0,
    result TEXT NOT NULL,
    elapsed_ms REAL NOT NULL DEFAULT 0.0,
    captcha_solved INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (attack_run_id) REFERENCES attack_runs(id)
)
"""

INDEX_SQL = [
    'CREATE INDEX IF NOT EXISTS idx_attack_runs_started_at ON attack_runs(started_at)',
    'CREATE INDEX IF NOT EXISTS idx_attack_run_events_run_id ON attack_run_events(attack_run_id)',
    'CREATE INDEX IF NOT EXISTS idx_attack_run_events_created_at ON attack_run_events(created_at)',
    'CREATE INDEX IF NOT EXISTS idx_login_attempts_attack_run_id ON login_attempts(attack_run_id)',
]


def migrate():
    if not os.path.exists(DB_PATH):
        print(f"[!] Veritabanı bulunamadı: {DB_PATH}")
        print('    → seed_db.py ile veritabanını oluşturun.')
        return

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute(ATTACK_RUNS_SQL)
    cur.execute(ATTACK_RUN_EVENTS_SQL)

    cur.execute('PRAGMA table_info(login_attempts)')
    columns = [row[1] for row in cur.fetchall()]

    if 'attack_run_id' not in columns:
        cur.execute('ALTER TABLE login_attempts ADD COLUMN attack_run_id INTEGER')
        print("[✓] 'attack_run_id' kolonu eklendi.")
    else:
        print("[✓] 'attack_run_id' kolonu zaten mevcut.")

    if 'attack_thread_id' not in columns:
        cur.execute('ALTER TABLE login_attempts ADD COLUMN attack_thread_id INTEGER')
        print("[✓] 'attack_thread_id' kolonu eklendi.")
    else:
        print("[✓] 'attack_thread_id' kolonu zaten mevcut.")

    for sql in INDEX_SQL:
        cur.execute(sql)

    conn.commit()
    conn.close()
    print('[✓] attack run migration tamamlandı.')


if __name__ == '__main__':
    migrate()
