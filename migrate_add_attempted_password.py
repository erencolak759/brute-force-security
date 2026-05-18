"""
Migration: login_attempts tablosuna attempted_password kolonu ekle.

Kullanım:
    python migrate_add_attempted_password.py
"""

import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(__file__), 'instance', 'app.db')


def migrate():
    if not os.path.exists(DB_PATH):
        print(f"[!] Veritabanı bulunamadı: {DB_PATH}")
        print("    → seed_db.py ile veritabanını oluşturun.")
        return

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute("PRAGMA table_info(login_attempts)")
    columns = [row[1] for row in cur.fetchall()]

    if 'attempted_password' in columns:
        print("[✓] 'attempted_password' kolonu zaten mevcut — migration atlandı.")
    else:
        cur.execute(
            "ALTER TABLE login_attempts ADD COLUMN attempted_password TEXT NOT NULL DEFAULT ''"
        )
        conn.commit()
        print("[✓] 'attempted_password' kolonu başarıyla eklendi.")

    conn.close()
    print("[✓] Migration tamamlandı.")


if __name__ == '__main__':
    migrate()
