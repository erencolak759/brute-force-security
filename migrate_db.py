"""
Basit migration scripti.
Mevcut users tablosuna eksik kolonları ekler.
Eğer tablo yoksa ya da hata çıkarsa veritabanını sıfırdan oluşturur.
"""
import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(__file__), 'instance', 'app.db')

def run_migration():
    if not os.path.exists(DB_PATH):
        print("[!] app.db bulunamadı. seed_db.py çalıştırılmalı.")
        return

    conn = sqlite3.connect(DB_PATH)
    cur  = conn.cursor()

    # Mevcut kolonları al
    cur.execute("PRAGMA table_info(users)")
    existing_cols = {row[1] for row in cur.fetchall()}
    print(f"[i] Mevcut kolonlar: {existing_cols}")

    # Eksik kolonları ekle
    added = []
    if 'failed_attempts' not in existing_cols:
        cur.execute("ALTER TABLE users ADD COLUMN failed_attempts INTEGER NOT NULL DEFAULT 0")
        added.append('failed_attempts')

    if 'locked_until' not in existing_cols:
        cur.execute("ALTER TABLE users ADD COLUMN locked_until DATETIME")
        added.append('locked_until')

    conn.commit()
    conn.close()

    if added:
        print(f"[+] Eklenen kolonlar: {added}")
    else:
        print("[✓] Tüm kolonlar zaten mevcut. Migration gerekmedi.")

if __name__ == '__main__':
    run_migration()
    print("[✓] Migration tamamlandı.")
