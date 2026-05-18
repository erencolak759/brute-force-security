"""
╔══════════════════════════════════════════════════════════════╗
║         BRUTE FORCE LAB — KARŞILAŞTIRMA RAPOR ÜRETICI       ║
╚══════════════════════════════════════════════════════════════╝

Kullanım:
    .\.venv\Scripts\python.exe generate_report.py

Çıktı dosyaları:
    reports/comparison_report.md
    reports/summary_metrics.json
"""

import sqlite3
import json
import os
import sys
from datetime import datetime
from collections import Counter

# ─────────────────────────────────────────────────────────────
# PATHS
# ─────────────────────────────────────────────────────────────
BASE_DIR    = os.path.dirname(os.path.abspath(__file__))
DB_PATH     = os.path.join(BASE_DIR, 'instance', 'app.db')
REPORTS_DIR = os.path.join(BASE_DIR, 'reports')
MD_PATH     = os.path.join(REPORTS_DIR, 'comparison_report.md')
JSON_PATH   = os.path.join(REPORTS_DIR, 'summary_metrics.json')

# ─────────────────────────────────────────────────────────────
# SABITLER
# ─────────────────────────────────────────────────────────────
MODES = ['vulnerable', 'secure', 'custom']

ALL_REASONS = [
    'success', 'wrong_password', 'user_not_found',
    'rate_limited', 'captcha_required', 'captcha_failed',
    'account_locked', 'lockout_triggered',
    'ip_blacklisted', 'ip_blocked',
]

BLOCKED_REASONS = {
    'rate_limited', 'account_locked', 'lockout_triggered',
    'ip_blocked', 'ip_blacklisted', 'captcha_failed', 'captcha_required',
}

MODE_LABELS = {
    'vulnerable': '💀 Vulnerable Mode',
    'secure':     '🛡️ Secure Mode',
    'custom':     '🔧 Custom Mode',
}

# ─────────────────────────────────────────────────────────────
# VERİTABANI OKUMA
# ─────────────────────────────────────────────────────────────
def load_attempts(db_path: str) -> list[dict]:
    """login_attempts tablosundan tüm kayıtları okur."""
    if not os.path.exists(db_path):
        print(f'[!] Veritabanı bulunamadı: {db_path}')
        print('    → seed_db.py çalıştırarak veritabanını oluşturun.')
        sys.exit(1)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur  = conn.cursor()

    # security_mode kolonu var mı?
    cur.execute("PRAGMA table_info(login_attempts)")
    cols = [row['name'] for row in cur.fetchall()]
    has_mode = 'security_mode' in cols

    if has_mode:
        cur.execute("""
            SELECT id, username, ip_address, success, reason, security_mode, timestamp
            FROM login_attempts
            ORDER BY timestamp ASC
        """)
    else:
        print('[!] security_mode kolonu yok. migrate_add_security_mode.py çalıştırın.')
        cur.execute("""
            SELECT id, username, ip_address, success, reason,
                   'unknown' AS security_mode, timestamp
            FROM login_attempts
            ORDER BY timestamp ASC
        """)

    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


# ─────────────────────────────────────────────────────────────
# MOD ANALİZİ
# ─────────────────────────────────────────────────────────────
def analyze_mode(attempts: list[dict]) -> dict:
    """Verilen deneme listesinden istatistik hesaplar."""
    if not attempts:
        return {
            'total':        0,
            'success':      0,
            'failed':       0,
            'blocked':      0,
            'success_pct':  0.0,
            'blocked_pct':  0.0,
            'top_reason':   '–',
            'start_time':   '–',
            'end_time':     '–',
            'reasons':      {r: 0 for r in ALL_REASONS},
            'no_data':      True,
        }

    total   = len(attempts)
    success = sum(1 for a in attempts if a['success'])
    failed  = total - success
    blocked = sum(1 for a in attempts if a['reason'] in BLOCKED_REASONS)

    reason_counter = Counter(a['reason'] for a in attempts)
    top_reason     = reason_counter.most_common(1)[0][0] if reason_counter else '–'

    # Zaman aralığı
    timestamps = [a['timestamp'] for a in attempts if a['timestamp']]
    start_time = min(timestamps) if timestamps else '–'
    end_time   = max(timestamps) if timestamps else '–'

    # Reason dağılımı (tanımlı 10 reason)
    reasons = {r: reason_counter.get(r, 0) for r in ALL_REASONS}
    # Bilinmeyen reason'lar da ekle
    for r, cnt in reason_counter.items():
        if r not in reasons:
            reasons[r] = cnt

    return {
        'total':       total,
        'success':     success,
        'failed':      failed,
        'blocked':     blocked,
        'success_pct': round(success / total * 100, 2) if total else 0.0,
        'blocked_pct': round(blocked / total * 100, 2) if total else 0.0,
        'top_reason':  top_reason,
        'start_time':  start_time,
        'end_time':    end_time,
        'reasons':     reasons,
        'no_data':     False,
    }


# ─────────────────────────────────────────────────────────────
# MARKDOWN TABLOSU YARDIMCISI
# ─────────────────────────────────────────────────────────────
def md_table(headers: list[str], rows: list[list]) -> str:
    col_widths = [max(len(str(h)), max((len(str(r[i])) for r in rows), default=0))
                  for i, h in enumerate(headers)]
    sep  = '|' + '|'.join('-' * (w + 2) for w in col_widths) + '|'
    head = '|' + '|'.join(f' {h:<{w}} ' for h, w in zip(headers, col_widths)) + '|'
    body = '\n'.join(
        '|' + '|'.join(f' {str(c):<{w}} ' for c, w in zip(row, col_widths)) + '|'
        for row in rows
    )
    return '\n'.join([head, sep, body])


# ─────────────────────────────────────────────────────────────
# MARKDOWN RAPOR ÜRET
# ─────────────────────────────────────────────────────────────
def generate_markdown(stats: dict, generated_at: str) -> str:
    v = stats['vulnerable']
    s = stats['secure']
    c = stats['custom']
    total_all = v['total'] + s['total'] + c['total']

    lines = []

    # ── BAŞLIK ──────────────────────────────────────────────
    lines += [
        '# 🔐 Brute Force Saldırı Simülatörü — Karşılaştırma Raporu',
        '',
        f'> **Oluşturulma:** {generated_at}  ',
        f'> **Toplam kayıt:** {total_all} login denemesi  ',
        f'> **Kaynak:** `instance/app.db` → `login_attempts` tablosu',
        '',
        '---',
        '',
    ]

    # ── 1. PROJE ÖZETİ ──────────────────────────────────────
    lines += [
        '## 1. Proje Özeti',
        '',
        'Bu rapor, **Brute Force Saldırı Simülatörü** eğitim laboratuvarında gerçekleştirilen',
        'login denemelerini mod bazında analiz etmektedir.',
        'Sistem üç farklı güvenlik profili üzerinde test edilmiştir:',
        '',
        '| Profil | Açıklama |',
        '|--------|----------|',
        '| 💀 Vulnerable Mode | Tüm savunmalar devre dışı — saldırılar doğrudan çalışır |',
        '| 🛡️ Secure Mode | Tüm savunmalar aktif — rate limiting, CAPTCHA, lockout, IP blacklist |',
        '| 🔧 Custom Mode | Savunmalar tek tek seçilir — kısmi koruma senaryoları |',
        '',
        '---',
        '',
    ]

    # ── 2. TEST ORTAMI ───────────────────────────────────────
    lines += [
        '## 2. Test Ortamı',
        '',
        '| Bileşen | Değer |',
        '|---------|-------|',
        '| Uygulama | Python / Flask |',
        '| Veritabanı | SQLite (`instance/app.db`) |',
        '| Saldırı Aracı | `attack/threaded_brute_force.py` |',
        '| Wordlist | `attack/wordlist.txt` |',
        '| Thread Sayısı | 3 (varsayılan) |',
        '| Hedef | `http://127.0.0.1:5001/auth/login` |',
        '| Test Kullanıcısı | `admin` / `admin123` |',
        '',
        '**Savunma Parametreleri:**',
        '',
        '| Savunma | Parametre |',
        '|---------|-----------|',
        '| Rate Limiting | 10 sn pencerede max 5 deneme (IP bazlı) |',
        '| Account Lockout | 5 başarısız giriş → 30 saniyelik kilit |',
        '| CAPTCHA | 3 başarısız girişten sonra matematik sorusu |',
        '| IP Blacklist | 10 başarısız giriş → 60 saniyelik IP engeli |',
        '',
        '---',
        '',
    ]

    # ── 3. GÜVENLİK MODLARI ────────────────────────────────
    lines += [
        '## 3. Kullanılan Güvenlik Modları',
        '',
        '### 3.1 Vulnerable Mode',
        '- Rate Limiting: **KAPALI**',
        '- CAPTCHA: **KAPALI**',
        '- Account Lockout: **KAPALI**',
        '- IP Blacklist: **KAPALI**',
        '- Brute force saldırıları hiçbir engelle karşılaşmadan devam eder.',
        '',
        '### 3.2 Secure Mode',
        '- Rate Limiting: **AÇIK**',
        '- CAPTCHA: **AÇIK**',
        '- Account Lockout: **AÇIK**',
        '- IP Blacklist: **AÇIK**',
        '- Katmanlı savunma mekanizmaları birlikte çalışır.',
        '',
        '### 3.3 Custom Mode',
        '- Savunmalar: **Kullanıcı Tanımlı**',
        '- Seçili mekanizmalar aktif, diğerleri devre dışı.',
        '',
        '---',
        '',
    ]

    # ── 4–6. MOD DETAYLARI ──────────────────────────────────
    def mode_section(num: int, mode: str, stat: dict) -> list[str]:
        label = MODE_LABELS[mode]
        sec   = []
        sec.append(f'## {num}. {label} Sonuçları')
        sec.append('')

        if stat['no_data']:
            sec.append('> ⚠️ **Bu mod için henüz test verisi bulunmamaktadır.**')
            sec.append('> Lab Settings\'ten bu modu seçip saldırı scriptini çalıştırın.')
            sec.append('')
            sec.append('---')
            sec.append('')
            return sec

        sec += [
            '### Genel Metrikler',
            '',
            f'| Metrik | Değer |',
            f'|--------|-------|',
            f'| Toplam Deneme | {stat["total"]} |',
            f'| Başarılı Giriş | {stat["success"]} |',
            f'| Başarısız Giriş | {stat["failed"]} |',
            f'| Engellenen Deneme | {stat["blocked"]} |',
            f'| Başarı Oranı | %{stat["success_pct"]} |',
            f'| Engelleme Oranı | %{stat["blocked_pct"]} |',
            f'| En Sık Reason | `{stat["top_reason"]}` |',
            f'| Test Başlangıcı | {stat["start_time"]} |',
            f'| Test Bitişi | {stat["end_time"]} |',
            '',
            '### Reason Dağılımı',
            '',
            '| Reason | Adet | Açıklama |',
            '|--------|------|----------|',
        ]

        reason_descs = {
            'success':           'Başarılı giriş',
            'wrong_password':    'Yanlış şifre',
            'user_not_found':    'Kullanıcı bulunamadı',
            'rate_limited':      'Rate limit tetiklendi',
            'captcha_required':  'CAPTCHA gerekli (cevap verilmedi)',
            'captcha_failed':    'CAPTCHA yanlış cevaplanldı',
            'account_locked':    'Hesap kilitli olduğu için reddedildi',
            'lockout_triggered': 'Hesap bu denemeyle kilitlendi',
            'ip_blacklisted':    'IP bu denemeyle kara listeye alındı',
            'ip_blocked':        'IP kara listede olduğu için reddedildi',
        }
        for reason in ALL_REASONS:
            count = stat['reasons'].get(reason, 0)
            if count > 0 or reason in ('success', 'wrong_password'):
                desc = reason_descs.get(reason, '–')
                sec.append(f'| `{reason}` | {count} | {desc} |')

        # Bilinmeyen reason'lar
        for reason, count in stat['reasons'].items():
            if reason not in ALL_REASONS and count > 0:
                sec.append(f'| `{reason}` | {count} | Diğer |')

        sec += ['', '---', '']
        return sec

    lines += mode_section(4, 'vulnerable', v)
    lines += mode_section(5, 'secure',     s)
    lines += mode_section(6, 'custom',     c)

    # ── 7. KARŞILAŞTIRMA TABLOSU ────────────────────────────
    lines += [
        '## 7. Mod Bazlı Karşılaştırma Tablosu',
        '',
        md_table(
            ['Metrik', '💀 Vulnerable', '🛡️ Secure', '🔧 Custom'],
            [
                ['Toplam Deneme',    v['total'],        s['total'],        c['total']],
                ['Başarılı Giriş',   v['success'],      s['success'],      c['success']],
                ['Başarısız Giriş',  v['failed'],       s['failed'],       c['failed']],
                ['Engellenen',       v['blocked'],      s['blocked'],      c['blocked']],
                ['Başarı Oranı',     f"%{v['success_pct']}", f"%{s['success_pct']}", f"%{c['success_pct']}"],
                ['Engelleme Oranı',  f"%{v['blocked_pct']}", f"%{s['blocked_pct']}", f"%{c['blocked_pct']}"],
                ['En Sık Reason',    v['top_reason'],   s['top_reason'],   c['top_reason']],
            ]
        ),
        '',
        '---',
        '',
    ]

    # ── 8. SAVUNMA ETKİSİ ───────────────────────────────────
    lines += [
        '## 8. Savunma Mekanizmalarının Etkisi',
        '',
    ]

    # Rate Limiting
    rl_v = v['reasons'].get('rate_limited', 0)
    rl_s = s['reasons'].get('rate_limited', 0)
    lines += [
        f'### Rate Limiting',
        f'- Vulnerable Mode\'da tetiklenme: **{rl_v}** kez',
        f'- Secure Mode\'da tetiklenme: **{rl_s}** kez',
        f'- Etki: {"Yüksek — saldırı hızını ciddi ölçüde düşürdü." if rl_s > 5 else "Sınırlı — daha uzun saldırıyla test edilmeli."}',
        '',
    ]

    # Account Lockout
    lo_v = v['reasons'].get('lockout_triggered', 0) + v['reasons'].get('account_locked', 0)
    lo_s = s['reasons'].get('lockout_triggered', 0) + s['reasons'].get('account_locked', 0)
    lines += [
        f'### Account Lockout',
        f'- Vulnerable Mode\'da kilit: **{lo_v}** kez',
        f'- Secure Mode\'da kilit: **{lo_s}** kez',
        f'- Etki: {"Etkili — hesap koruması sağladı." if lo_s > 0 else "Test için yeterli veri yok."}',
        '',
    ]

    # CAPTCHA
    ca_v = v['reasons'].get('captcha_failed', 0) + v['reasons'].get('captcha_required', 0)
    ca_s = s['reasons'].get('captcha_failed', 0) + s['reasons'].get('captcha_required', 0)
    lines += [
        f'### CAPTCHA',
        f'- Vulnerable Mode\'da CAPTCHA: **{ca_v}** kez',
        f'- Secure Mode\'da CAPTCHA: **{ca_s}** kez',
        f'- Etki: {"Bot trafiğini yavaşlattı." if ca_s > 0 else "Secure Mode testinde CAPTCHA tetiklenmedi."}',
        '',
    ]

    # IP Blacklist
    ip_v = v['reasons'].get('ip_blacklisted', 0) + v['reasons'].get('ip_blocked', 0)
    ip_s = s['reasons'].get('ip_blacklisted', 0) + s['reasons'].get('ip_blocked', 0)
    lines += [
        f'### IP Blacklist',
        f'- Vulnerable Mode\'da IP engeli: **{ip_v}** kez',
        f'- Secure Mode\'da IP engeli: **{ip_s}** kez',
        f'- Etki: {"IP engeli devreye girdi — saldırı durduruldu." if ip_s > 0 else "Saldırı tamamlanmadan IP engeli tetiklenmedi."}',
        '',
        '---',
        '',
    ]

    # ── 9. DEĞERLENDİRME ────────────────────────────────────
    lines += ['## 9. Kısa Değerlendirme', '']

    if v['total'] > 0 and s['total'] > 0:
        diff_success = v['success_pct'] - s['success_pct']
        diff_blocked = s['blocked_pct'] - v['blocked_pct']
        lines += [
            f'- **Vulnerable → Secure geçişinde** başarı oranı %{diff_success:.1f} düştü.',
            f'- **Engelleme oranı** Secure Mode\'da Vulnerable\'a göre %{diff_blocked:.1f} arttı.',
            f'- Katmanlı savunma sistemi (rate limiting + lockout + CAPTCHA + IP blacklist) birlikte ',
            f'  çalıştığında brute force saldırılarına karşı belirgin bir direnç sağlamaktadır.',
            '',
        ]
    else:
        lines += [
            '- Karşılaştırma için her iki modda da veri gereklidir.',
            '- Vulnerable Mode ve Secure Mode testlerini tamamlayıp raporu yeniden oluşturun.',
            '',
        ]

    lines += [
        '**Zafiyetler (mevcut sistem):**',
        '- Şifreler veritabanında düz metin (plaintext) olarak saklanıyor.',
        '- CAPTCHA sayacı tarayıcı session\'ına bağlı; gizli sekmeyle atlatılabilir.',
        '- Session yönetimi basit tutulmuştur; token tabanlı kimlik doğrulama yok.',
        '',
        '---',
        '',
    ]

    # ── 10. SONUÇ ───────────────────────────────────────────
    lines += [
        '## 10. Sonuç',
        '',
        'Bu laboratuvar çalışması, **savunma mekanizmalarının brute force saldırılarına etkisini**',
        'somut verilerle göstermektedir:',
        '',
        '1. **Savunmasız sistem (Vulnerable Mode):** Saldırılar hiçbir engelle karşılaşmadan',
        '   hedef şifreye ulaşabilmektedir.',
        '2. **Güvenli sistem (Secure Mode):** Katmanlı savunma yapısı sayesinde saldırıların',
        '   büyük çoğunluğu engellenmektedir.',
        '3. **Özel mod (Custom Mode):** Savunmaların tek tek açılıp kapatılması, her mekanizmanın',
        '   bireysel etkisini gözlemlemeye olanak tanımaktadır.',
        '',
        '> **Not:** Bu sistem yalnızca eğitim amaçlıdır.',
        '> Gerçek sistemlere karşı kullanılması yasal değildir.',
        '',
        '---',
        '',
        f'*Rapor otomatik olarak `generate_report.py` tarafından oluşturulmuştur.*  ',
        f'*Tarih: {generated_at}*',
    ]

    return '\n'.join(lines)


# ─────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────
def main():
    generated_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print('╔══════════════════════════════════════════════════════╗')
    print('║        BRUTE FORCE LAB — RAPOR ÜRETICI              ║')
    print('╚══════════════════════════════════════════════════════╝')
    print(f'  Tarih: {generated_at}')
    print(f'  DB   : {DB_PATH}')
    print()

    # 1) Veri oku
    print('[1/4] Veritabanı okunuyor...')
    all_attempts = load_attempts(DB_PATH)
    print(f'      → {len(all_attempts)} kayıt yüklendi.')

    # 2) Mod bazlı gruplama
    print('[2/4] Mod bazlı analiz yapılıyor...')
    grouped = {mode: [] for mode in MODES}
    grouped['unknown'] = []
    for a in all_attempts:
        m = a.get('security_mode', 'unknown')
        target = m if m in MODES else 'unknown'
        grouped[target].append(a)

    stats = {mode: analyze_mode(grouped[mode]) for mode in MODES}

    for mode in MODES:
        st = stats[mode]
        if st['no_data']:
            print(f'      [{MODE_LABELS[mode]}] → veri yok')
        else:
            print(f'      [{MODE_LABELS[mode]}] → {st["total"]} deneme | '
                  f'%{st["success_pct"]} başarı | %{st["blocked_pct"]} engel')

    # 3) JSON kaydet
    print('[3/4] JSON metrikleri kaydediliyor...')
    os.makedirs(REPORTS_DIR, exist_ok=True)

    summary_json = {
        'generated_at': generated_at,
        'total_records': len(all_attempts),
        'modes': {},
    }
    for mode in MODES:
        st = stats[mode]
        summary_json['modes'][mode] = {
            'total':        st['total'],
            'success':      st['success'],
            'failed':       st['failed'],
            'blocked':      st['blocked'],
            'success_pct':  st['success_pct'],
            'blocked_pct':  st['blocked_pct'],
            'top_reason':   st['top_reason'],
            'start_time':   st['start_time'],
            'end_time':     st['end_time'],
            'reasons':      st['reasons'],
        }

    with open(JSON_PATH, 'w', encoding='utf-8') as f:
        json.dump(summary_json, f, ensure_ascii=False, indent=2)
    print(f'      → Kaydedildi: {JSON_PATH}')

    # 4) Markdown oluştur
    print('[4/4] Markdown raporu oluşturuluyor...')
    md_content = generate_markdown(stats, generated_at)

    with open(MD_PATH, 'w', encoding='utf-8') as f:
        f.write(md_content)
    print(f'      → Kaydedildi: {MD_PATH}')

    # Özet
    print()
    print('══════════════════════════════════════════════════════')
    print('  RAPOR TAMAMLANDI')
    print('══════════════════════════════════════════════════════')
    print(f'  📄 Markdown : reports/comparison_report.md')
    print(f'  📊 JSON     : reports/summary_metrics.json')
    print()

    v, s, c = stats['vulnerable'], stats['secure'], stats['custom']
    print('  MOD ÖZET TABLOSU:')
    print(f'  {"Mod":<20} {"Toplam":>8} {"Başarılı":>10} {"Engellendi":>12} {"Başarı %":>10} {"Engel %":>9}')
    print('  ' + '-' * 73)
    for mode, st in [('Vulnerable', v), ('Secure', s), ('Custom', c)]:
        if st['no_data']:
            print(f'  {mode:<20} {"–":>8} {"–":>10} {"–":>12} {"–":>10} {"–":>9}')
        else:
            print(f'  {mode:<20} {st["total"]:>8} {st["success"]:>10} '
                  f'{st["blocked"]:>12} {st["success_pct"]:>9}% {st["blocked_pct"]:>8}%')
    print()


if __name__ == '__main__':
    main()
