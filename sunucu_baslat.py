#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════╗
║        SUNUCU BAŞLATICI  v1.0            ║
╚══════════════════════════════════════════╝
Kullanım: python sunucu_baslat.py
"""

import subprocess
import sys
import os
import time

# ─── Renk Kodları ────────────────────────────────────────────────
R  = "\033[31m"   # Kırmızı
G  = "\033[32m"   # Yeşil
Y  = "\033[33m"   # Sarı
B  = "\033[34m"   # Mavi
M  = "\033[35m"   # Mor
C  = "\033[36m"   # Cyan
W  = "\033[97m"   # Beyaz parlak
DIM = "\033[2m"   # Soluk
RST = "\033[0m"   # Sıfırla
BOLD = "\033[1m"  # Kalın

def cls():
    os.system("cls" if os.name == "nt" else "clear")

def banner():
    cls()
    print(f"""
{C}╔{'═'*54}╗
║{W}{BOLD}   🛡️  BRUTE FORCE SİMULASYON SİSTEMİ  🛡️          {C}  ║
║{DIM}{'─'*54}{C}║
║{G}   SUNUCU BAŞLATICI                                   {C}║
║{DIM}   Flask Web Uygulaması • Port 5001                  {C}║
╚{'═'*54}╝{RST}
""")

def adim(n, toplam, mesaj):
    bar = f"[{G}{'█' * n}{'░' * (toplam - n)}{RST}]"
    print(f"  {bar} {DIM}({n}/{toplam}){RST}  {W}{mesaj}{RST}")
    time.sleep(0.4)

BASE = os.path.dirname(os.path.abspath(__file__))
PYTHON = os.path.join(BASE, ".venv", "Scripts", "python.exe")
RUN_PY = os.path.join(BASE, "run.py")

def main():
    banner()

    print(f"  {DIM}Proje dizini : {BASE}{RST}\n")

    # Adım 1: Bağımlılık kontrolü
    adim(1, 3, "Bağımlılıklar kontrol ediliyor...")
    subprocess.run(
        [PYTHON, "-m", "pip", "install", "tzdata", "--quiet"],
        check=False
    )

    # Adım 2: Ortam hazır
    adim(2, 3, "Flask ortamı hazırlanıyor...")

    # Adım 3: Başlat
    adim(3, 3, "Sunucu başlatılıyor...")

    print(f"""
{C}{'─'*56}{RST}
  {Y}🌐  Tarayıcıdan açın  →  {W}{BOLD}http://127.0.0.1:5001{RST}
{C}{'─'*56}{RST}
  {DIM}Bu terminali KAPATMAYIN!  •  Durdurmak: Ctrl+C{RST}
{C}{'─'*56}{RST}
""")

    try:
        subprocess.run([PYTHON, RUN_PY], cwd=BASE, check=True)
    except KeyboardInterrupt:
        print(f"\n\n  {R}⛔  Sunucu durduruldu.{RST}\n")
    except subprocess.CalledProcessError as e:
        print(f"\n  {R}❌  Hata: {e}{RST}\n")

    print(f"  {DIM}Çıkmak için Enter'a basın...{RST}")
    input()

if __name__ == "__main__":
    # Windows'ta ANSI renk desteğini aç
    if os.name == "nt":
        os.system("color")
    main()
