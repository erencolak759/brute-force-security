"""
Migration: login_attempts tablosuna security_mode kolonu ekle.

Kullanım:
    .\.venv\Scripts\python.exe migrate_add_security_mode.py
"""

import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), 'instance', 'app.db')

def migrate():
    if not os.path.exists(DB_PATH):
        print(f"[!] Veritabanı bulunamadı: {DB_PATH}")
        print("    → seed_db.py ile veritabanını oluşturun.")
        return

    conn = sqlite3.connect(DB_PATH)
    cur  = conn.cursor()

    # Mevcut kolonları kontrol et
    cur.execute("PRAGMA table_info(login_attempts)")
    columns = [row[1] for row in cur.fetchall()]

    if 'security_mode' in columns:
        print("[✓] 'security_mode' kolonu zaten mevcut — migration atlandı.")
    else:
        cur.execute(
            "ALTER TABLE login_attempts ADD COLUMN security_mode TEXT NOT NULL DEFAULT 'unknown'"
        )
        conn.commit()
        print("[✓] 'security_mode' kolonu başarıyla eklendi.")

    # Mevcut kayıtlara 'unknown' değeri zaten default olarak set edildi.
    # İsteğe bağlı: Eski kayıtları belirli bir modla etiketlemek isterseniz:
    # cur.execute("UPDATE login_attempts SET security_mode = 'secure' WHERE security_mode = 'unknown'")
    # conn.commit()

    conn.close()
    print("[✓] Migration tamamlandı.")

if __name__ == '__main__':
    migrate()
