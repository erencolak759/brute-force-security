#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════╗
║     NORMAL BRUTE FORCE SALDIRISI v1.0    ║
╚══════════════════════════════════════════╝
Kullanım: python saldiri_normal.py
"""

import subprocess
import sys
import os
import time

# ─── Renk Kodları ────────────────────────────────────────────────
R    = "\033[31m"
G    = "\033[32m"
Y    = "\033[33m"
B    = "\033[34m"
M    = "\033[35m"
C    = "\033[36m"
W    = "\033[97m"
DIM  = "\033[2m"
RST  = "\033[0m"
BOLD = "\033[1m"

def cls():
    os.system("cls" if os.name == "nt" else "clear")

def banner():
    cls()
    print(f"""
{R}╔{'═'*54}╗
║{W}{BOLD}   ⚔️   NORMAL BRUTE FORCE SALDIRISI  ⚔️            {R}  ║
║{DIM}{'─'*54}{R}║
║{Y}   MOD  :  Honeypot KAPALI                           {R}║
║{DIM}   Hedef :  http://127.0.0.1:5001/login              {R}║
║{DIM}   Yöntem:  Kelime listesiyle şifre deneme           {R}║
╚{'═'*54}╝{RST}
""")

def uyari_ekrani():
    banner()
    print(f"  {Y}⚠️  DİKKAT:{RST}  Önce sunucu çalışıyor olmalı!")
    print(f"  {DIM}Sunucu için  →  {W}python sunucu_baslat.py{RST}\n")

    for i in range(3, 0, -1):
        print(f"  {R}{BOLD}{i}{RST}  saniye sonra saldırı başlıyor...   ", end="\r")
        time.sleep(1)

    print(f"  {G}🚀 Saldırı başlatıldı!{' '*30}{RST}\n")
    print(f"{R}{'─'*56}{RST}\n")

BASE   = os.path.dirname(os.path.abspath(__file__))
PYTHON = os.path.join(BASE, ".venv", "Scripts", "python.exe")
ATTACK = os.path.join(BASE, "attack", "brute_force.py")

def main():
    uyari_ekrani()

    try:
        subprocess.run([PYTHON, ATTACK], cwd=BASE, check=True)
    except KeyboardInterrupt:
        print(f"\n\n  {Y}⚠️  Saldırı kullanıcı tarafından durduruldu.{RST}\n")
    except subprocess.CalledProcessError as e:
        print(f"\n  {R}❌  Hata: {e}{RST}\n")
    except FileNotFoundError:
        print(f"\n  {R}❌  brute_force.py bulunamadı: {ATTACK}{RST}\n")

    print(f"\n  {DIM}Çıkmak için Enter'a basın...{RST}")
    input()

if __name__ == "__main__":
    if os.name == "nt":
        os.system("color")
    main()
