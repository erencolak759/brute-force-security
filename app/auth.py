from flask import Blueprint, render_template, request, flash, redirect, url_for, session, make_response
from app import db
from app.models import User, LoginAttempt, IPBlacklist
from app import security_config
from datetime import datetime, timedelta
import time
import random

bp = Blueprint('auth', __name__)

# ─────────────────────────────────────────────────────
# RATE LİMİTİNG AYARLARI
# ─────────────────────────────────────────────────────
RATE_LIMIT_MAX    = 5   # Pencere içinde izin verilen max deneme
RATE_LIMIT_WINDOW = 10  # Pencere süresi (saniye)

_rate_store: dict[str, list[float]] = {}

# ─────────────────────────────────────────────────────
# ACCOUNT LOCKOUT AYARLARI
# ─────────────────────────────────────────────────────
LOCKOUT_MAX      = 5   # Bu kadar başarısız denemeden sonra hesap kilitlenir
LOCKOUT_DURATION = 30  # Kilit süresi (saniye)

# ─────────────────────────────────────────────────────
# CAPTCHA AYARLARI
# ─────────────────────────────────────────────────────
CAPTCHA_THRESHOLD = 3   # Kaç başarısız denemeden sonra CAPTCHA gösterilsin

# ─────────────────────────────────────────────────────
# IP BLACKLİST AYARLARI
# ─────────────────────────────────────────────────────
IP_BL_THRESHOLD = 10   # Bu kadar başarısız girişten sonra IP kara listeye alınır
IP_BL_DURATION  = 60   # Kara liste süresi (saniye)

# IP başına toplam başarısız deneme sayısı (in-memory)
_ip_fail_count: dict[str, int] = {}


# ═══════════════════════════════════════════════════
# RATE LİMİT KONTROLÜ (Sliding Window)
# ═══════════════════════════════════════════════════
def is_rate_limited(ip: str) -> tuple[bool, int]:
    now          = time.time()
    window_start = now - RATE_LIMIT_WINDOW

    if ip not in _rate_store:
        _rate_store[ip] = []

    _rate_store[ip] = [t for t in _rate_store[ip] if t > window_start]

    if len(_rate_store[ip]) >= RATE_LIMIT_MAX:
        oldest   = _rate_store[ip][0]
        retry_in = int(RATE_LIMIT_WINDOW - (now - oldest)) + 1
        return True, retry_in

    _rate_store[ip].append(now)
    return False, 0


# ═══════════════════════════════════════════════════
# IP BLACKLİST KONTROLÜ
# ═══════════════════════════════════════════════════
def get_blacklist_entry(ip: str):
    """
    Verilen IP için aktif kara liste kaydını döndürür.
    Süresi dolmuş kayıtları DB'den siler ve None döner.
    """
    entry = IPBlacklist.query.filter_by(ip_address=ip).first()
    if entry is None:
        return None
    if entry.is_active():
        return entry
    # Süre dolmuş → kaydı sil, sayacı sıfırla
    db.session.delete(entry)
    db.session.commit()
    _ip_fail_count.pop(ip, None)
    return None


def record_ip_failure(ip: str, username: str) -> bool:
    """
    IP için başarısız deneme sayacını artırır.
    IP_BL_THRESHOLD'a ulaşılırsa kara listeye ekler.

    Returns:
        True  → IP bu çağrıyla kara listeye alındı  (ip_blacklisted)
        False → Sadece sayaç artırıldı
    """
    _ip_fail_count[ip] = _ip_fail_count.get(ip, 0) + 1

    if _ip_fail_count[ip] >= IP_BL_THRESHOLD:
        # Mevcut kayıt varsa güncelle, yoksa yeni oluştur
        entry = IPBlacklist.query.filter_by(ip_address=ip).first()
        if entry is None:
            entry = IPBlacklist(
                ip_address    = ip,
                reason        = f'too_many_failures (user={username})',
                blocked_until = datetime.utcnow() + timedelta(seconds=IP_BL_DURATION),
            )
            db.session.add(entry)
        else:
            # Süreyi uzat
            entry.blocked_until = datetime.utcnow() + timedelta(seconds=IP_BL_DURATION)
        db.session.commit()
        _ip_fail_count[ip] = 0   # Sayacı sıfırla
        return True

    return False


def reset_ip_failure(ip: str):
    """Başarılı girişte IP sayacını sıfırla."""
    _ip_fail_count.pop(ip, None)


# ═══════════════════════════════════════════════════
# ACCOUNT LOCKOUT KONTROLÜ
# ═══════════════════════════════════════════════════
def handle_failed_attempt(user: User) -> bool:
    """
    Başarısız girişten sonra failed_attempts sayacını artırır.
    LOCKOUT_MAX'e ulaşılırsa hesabı kilitler.

    Returns:
        True  → Bu deneme kilidi tetikledi (lockout_triggered)
        False → Sadece sayaç artırıldı
    """
    user.failed_attempts += 1
    lockout_triggered = False

    if user.failed_attempts >= LOCKOUT_MAX:
        user.locked_until = datetime.utcnow() + timedelta(seconds=LOCKOUT_DURATION)
        lockout_triggered = True

    db.session.commit()
    return lockout_triggered


def reset_lockout(user: User):
    """Başarılı girişten sonra sayacı ve kilidi sıfırla."""
    user.failed_attempts = 0
    user.locked_until    = None
    db.session.commit()


# ═══════════════════════════════════════════════════
# CAPTCHA: SORU ÜRET / YÖNELİT
# ═══════════════════════════════════════════════════
def generate_captcha() -> tuple[str, int]:
    a = random.randint(1, 9)
    b = random.randint(1, 9)
    return f"{a} + {b}", a + b


def refresh_captcha():
    question, answer = generate_captcha()
    session['captcha_question'] = question
    session['captcha_answer']   = answer


def is_captcha_required() -> bool:
    """
    CAPTCHA gerekli mi?
    - security_config'de 'captcha' kapalıysa her zaman False döner
    - Açıksa session sayacına bak
    """
    if not security_config.is_enabled('captcha'):
        return False
    return session.get('captcha_fail_count', 0) >= CAPTCHA_THRESHOLD


def clear_captcha_session():
    session.pop('captcha_question',   None)
    session.pop('captcha_answer',     None)
    session.pop('captcha_fail_count', None)


# ═══════════════════════════════════════════════════
# LOG YARDIMCISI
# ═══════════════════════════════════════════════════
def _parse_attack_header(name: str) -> int | None:
    raw = (request.headers.get(name) or '').strip()
    if not raw:
        return None
    try:
        value = int(raw)
    except ValueError:
        return None
    return value if value > 0 else None


def log_attempt(username: str, success: bool, reason: str, attempted_password: str = ''):
    """
    reason değerleri:
        success           | wrong_password    | user_not_found
        rate_limited      | account_locked    | lockout_triggered
        captcha_required  | captcha_failed
        ip_blacklisted    | ip_blocked
    """
    attempt = LoginAttempt(
        username           = username,
        attempted_password = (attempted_password or '')[:255],
        ip_address         = request.remote_addr or '0.0.0.0',
        success            = success,
        reason             = reason,
        security_mode      = security_config.get_mode(),
        attack_run_id      = _parse_attack_header('X-Attack-Run-Id'),
        attack_thread_id   = _parse_attack_header('X-Attack-Thread-Id'),
    )
    db.session.add(attempt)
    db.session.commit()


# ═══════════════════════════════════════════════════
# LOGIN ENDPOINT
# ═══════════════════════════════════════════════════
@bp.route('/login', methods=['GET', 'POST'])
def login():

    # GET: CAPTCHA gerekiyorsa soru üret; kapalıysa eski session'ı temizle
    if request.method == 'GET':
        if security_config.is_enabled('captcha'):
            if is_captcha_required() and 'captcha_question' not in session:
                refresh_captcha()
        else:
            # CAPTCHA devre dışı → eski session verilerini temizle
            clear_captcha_session()

        return render_template(
            'login.html',
            title            = 'Giriş Yap',
            captcha_required = is_captcha_required(),
            captcha_question = session.get('captcha_question', ''),
            sec              = security_config.get_config(),
        )

    # ── POST ────────────────────────────────────────
    ip       = request.remote_addr or '0.0.0.0'
    username = request.form.get('username', '').strip()
    password = request.form.get('password', '')

    def _render_login(status_code: int):
        """
        Engelleme durumlarında login sayfasını belirtilen HTTP koduyla döndür.
        CAPTCHA kapalıysa göstermez.
        """
        if security_config.is_enabled('captcha'):
            if is_captcha_required() and 'captcha_question' not in session:
                refresh_captcha()
        else:
            clear_captcha_session()
        return make_response(
            render_template(
                'login.html',
                title            = 'Giriş Yap',
                captcha_required = is_captcha_required(),
                captcha_question = session.get('captcha_question', ''),
                sec              = security_config.get_config(),
            ),
            status_code,
        )

    def _redirect_login():
        """Normal başarısız giriş → tarayıcıya redirect (flash mesajı sonraki sayfada görünür)."""
        if is_captcha_required() and 'captcha_question' not in session:
            refresh_captcha()
        return redirect(url_for('auth.login'))

    # ── ADIM 1: IP Blacklist kontrolü ────────────────
    # (Her şeyden önce — doğru şifre de olsa engelle)
    if security_config.is_enabled('ip_blacklist'):
        bl_entry = get_blacklist_entry(ip)
        if bl_entry:
            remaining = bl_entry.seconds_remaining()
            log_attempt(username, success=False, reason='ip_blocked', attempted_password=password)
            flash(
                f'🚫 IP adresiniz kara listede. '
                f'Lütfen {remaining} saniye sonra tekrar deneyin.',
                'danger'
            )
            return _render_login(403)

    # ── ADIM 2: Rate limit kontrolü ──────────────────
    if security_config.is_enabled('rate_limiting'):
        limited, retry_after = is_rate_limited(ip)
        if limited:
            log_attempt(username, success=False, reason='rate_limited', attempted_password=password)
            flash(f'⚡ Çok fazla deneme! Lütfen {retry_after} saniye bekleyin.', 'warning')
            return _render_login(429)

    # ── ADIM 3: CAPTCHA kontrolü ─────────────────────
    if security_config.is_enabled('captcha') and is_captcha_required():
        captcha_type = security_config.get_config().get('captcha_type', 'math')

        if captcha_type == 'recaptcha':
            recaptcha_response = request.form.get('g-recaptcha-response', '')
            if not recaptcha_response:
                log_attempt(username, success=False, reason='captcha_required', attempted_password=password)
                flash('🤖 Lütfen reCAPTCHA doğrulamasını tamamlayın.', 'warning')
                return _redirect_login()

            import requests as req_lib
            try:
                verify_response = req_lib.post(
                    'https://www.google.com/recaptcha/api/siteverify',
                    data={
                        'secret': '6Lf42_AsAAAAALvSCHY3p8WLP3abY5NOQ292-LZN',
                        'response': recaptcha_response,
                        'remoteip': ip
                    },
                    timeout=5
                ).json()
                success = verify_response.get('success', False)
            except Exception:
                success = False

            if not success:
                log_attempt(username, success=False, reason='captcha_failed', attempted_password=password)
                flash('🤖 reCAPTCHA doğrulaması başarısız oldu.', 'warning')
                return _redirect_login()

            # reCAPTCHA başarılı → fail count'u sıfırla veya azalt ki bir süre sormasın (veya session pop yap)
            session.pop('captcha_fail_count', None)
        else:
            user_captcha_raw = request.form.get('captcha', '').strip()

            if not user_captcha_raw:
                log_attempt(username, success=False, reason='captcha_required', attempted_password=password)
                flash('🤖 Lütfen güvenlik sorusunu cevaplayın.', 'warning')
                refresh_captcha()
                return _redirect_login()

            try:
                user_captcha = int(user_captcha_raw)
            except ValueError:
                log_attempt(username, success=False, reason='captcha_failed', attempted_password=password)
                flash('🤖 Güvenlik sorusu cevabı geçersiz.', 'warning')
                refresh_captcha()
                return _redirect_login()

            if user_captcha != session.get('captcha_answer'):
                log_attempt(username, success=False, reason='captcha_failed', attempted_password=password)
                flash('🤖 Güvenlik sorusu yanlış cevaplandı. Lütfen tekrar deneyin.', 'warning')
                refresh_captcha()
                return _redirect_login()

            # CAPTCHA doğru → tek kullanımlık, temizle
            session.pop('captcha_question', None)
            session.pop('captcha_answer',   None)

    # ── ADIM 4: Kullanıcı var mı? ────────────────────
    user = User.query.filter_by(username=username).first()

    if not user:
        session['captcha_fail_count'] = session.get('captcha_fail_count', 0) + 1
        just_blacklisted = record_ip_failure(ip, username)
        if just_blacklisted:
            log_attempt(username, success=False, reason='ip_blacklisted', attempted_password=password)
            flash(
                f'🚫 IP adresiniz {IP_BL_DURATION} saniye kara listeye alındı. '
                f'Çok fazla başarısız deneme yapıldı.',
                'danger'
            )
        else:
            log_attempt(username, success=False, reason='user_not_found', attempted_password=password)
            flash('Hatalı kullanıcı adı veya şifre.', 'danger')
        return _redirect_login()

    # ── ADIM 5: Hesap zaten kilitli mi? ──────────────
    if security_config.is_enabled('account_lockout') and user.is_locked():
        remaining = user.seconds_until_unlock()
        log_attempt(username, success=False, reason='account_locked', attempted_password=password)
        flash(f'🔒 Hesap kilitli. Lütfen {remaining} saniye sonra tekrar deneyin.', 'warning')
        return _render_login(403)

    # ── ADIM 6: Şifre kontrolü ───────────────────────
    if user.password != password:
        session['captcha_fail_count'] = session.get('captcha_fail_count', 0) + 1
        if is_captcha_required() and 'captcha_question' not in session:
            refresh_captcha()

        # IP sayacını artır → kara listeye alındı mı? (sadece aktifse)
        if security_config.is_enabled('ip_blacklist'):
            just_blacklisted = record_ip_failure(ip, username)
            if just_blacklisted:
                log_attempt(username, success=False, reason='ip_blacklisted', attempted_password=password)
                flash(
                    f'🚫 IP adresiniz {IP_BL_DURATION} saniye kara listeye alındı. '
                    f'Çok fazla başarısız deneme yapıldı.',
                    'danger'
                )
                return _render_login(403)

        # Account lockout (sadece aktifse)
        just_locked = False
        if security_config.is_enabled('account_lockout'):
            just_locked = handle_failed_attempt(user)
        if just_locked:
            log_attempt(username, success=False, reason='lockout_triggered', attempted_password=password)
            flash(
                f'🔒 Hesabınız {LOCKOUT_DURATION} saniye kilitlendi. '
                f'Çok fazla başarısız deneme yapıldı.',
                'warning'
            )
        else:
            remaining_attempts = LOCKOUT_MAX - user.failed_attempts
            log_attempt(username, success=False, reason='wrong_password', attempted_password=password)
            flash(
                f'Hatalı kullanıcı adı veya şifre. '
                f'({remaining_attempts} deneme hakkınız kaldı)',
                'danger'
            )

        return _redirect_login()

    # ── ADIM 7: Başarılı giriş ───────────────────────
    reset_lockout(user)
    reset_ip_failure(ip)
    clear_captcha_session()
    log_attempt(username, success=True, reason='success', attempted_password=password)
    session['username'] = user.username
    flash('✅ Giriş başarılı! Hoş geldiniz.', 'success')
    return redirect(url_for('main.dashboard'))


# ═══════════════════════════════════════════════════
# LOGOUT ENDPOINT
# ═══════════════════════════════════════════════════
@bp.route('/logout')
def logout():
    session.clear()
    flash('Çıkış yapıldı.', 'success')
    return redirect(url_for('main.index'))
