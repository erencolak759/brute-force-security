from flask import Blueprint, render_template, session, request, redirect, url_for, flash, jsonify, abort
from app.models import LoginAttempt, User, IPBlacklist, AttackRun, AttackRunEvent
from app import security_config, db
from datetime import datetime, timedelta
import os
import csv

bp = Blueprint('main', __name__)

BASE_DIR    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORTS_DIR = os.path.join(BASE_DIR, 'reports')
LOCAL_IPS   = {'127.0.0.1', '::1', '::ffff:127.0.0.1', 'localhost'}

OUTCOME_META = {
    'success_found':     {'label': 'Parola bulundu',      'class': 'outcome-success'},
    'completed_no_match': {'label': 'Eşleşme bulunamadı', 'class': 'outcome-neutral'},
    'stopped_blocked':   {'label': 'Savunma tarafından durduruldu', 'class': 'outcome-warn'},
    'aborted':           {'label': 'Yarım kaldı',         'class': 'outcome-fail'},
    'error':             {'label': 'Hata ile sonlandı',   'class': 'outcome-fail'},
}

RESULT_META = {
    'SUCCESS':             {'label': 'SUCCESS',             'class': 'result-success'},
    'FAIL':                {'label': 'FAIL',                'class': 'result-fail'},
    'RATE_LIMITED':        {'label': 'RATE_LIMITED',        'class': 'result-warn'},
    'FORBIDDEN':           {'label': 'FORBIDDEN',           'class': 'result-blocked'},
    'TIMEOUT':             {'label': 'TIMEOUT',             'class': 'result-fail'},
    'CONNECTION_ERROR':    {'label': 'CONNECTION_ERROR',    'class': 'result-fail'},
    'CAPTCHA_PARSE_ERROR': {'label': 'CAPTCHA_PARSE_ERROR', 'class': 'result-warn'},
}

REASON_META = {
    'success':            'reason-success',
    'wrong_password':     'reason-warn',
    'user_not_found':     'reason-fail',
    'rate_limited':       'reason-amber',
    'account_locked':     'reason-blocked',
    'lockout_triggered':  'reason-blocked',
    'captcha_required':   'reason-purple',
    'captcha_failed':     'reason-purple',
    'ip_blacklisted':     'reason-fail',
    'ip_blocked':         'reason-fail',
}


@bp.app_context_processor
def inject_attack_log_meta():
    return {
        'outcome_meta': OUTCOME_META,
        'result_meta': RESULT_META,
        'reason_meta': REASON_META,
    }


def _is_local_request() -> bool:
    remote_addr = request.remote_addr or ''
    return remote_addr in LOCAL_IPS


def _require_local_api():
    if _is_local_request():
        return None
    return jsonify({'error': 'attack run API yalnızca localhost üzerinden kullanılabilir'}), 403


def _coerce_int(value, default=0, minimum=None):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = default
    if minimum is not None:
        parsed = max(minimum, parsed)
    return parsed


def _coerce_float(value, default=0.0, minimum=None):
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        parsed = default
    if minimum is not None:
        parsed = max(minimum, parsed)
    return parsed


@bp.route('/')
def index():
    cfg = security_config.get_config()
    return render_template('index.html', title='Ana Sayfa', sec=cfg)


@bp.route('/dashboard')
def dashboard():
    username = session.get('username', 'Kullanıcı')
    cfg      = security_config.get_config()

    user = User.query.filter_by(username=username).first()
    lockout_info = {
        'failed_attempts': user.failed_attempts if user else 0,
        'is_locked':       user.is_locked()     if user else False,
        'seconds_left':    user.seconds_until_unlock() if user else 0,
    }

    active_blacklist = [e for e in IPBlacklist.query.all() if e.is_active()]
    blacklist_count  = len(active_blacklist)

    total_attempts   = LoginAttempt.query.count()
    locked_count     = (LoginAttempt.query.filter_by(reason='account_locked').count() +
                        LoginAttempt.query.filter_by(reason='lockout_triggered').count())
    blocked_ip_count = (LoginAttempt.query.filter_by(reason='ip_blocked').count() +
                        LoginAttempt.query.filter_by(reason='ip_blacklisted').count())

    return render_template(
        'dashboard.html',
        title            = 'Dashboard',
        username         = username,
        lockout_info     = lockout_info,
        total_attempts   = total_attempts,
        locked_count     = locked_count,
        blacklist_count  = blacklist_count,
        blocked_ip_count = blocked_ip_count,
        sec              = cfg,
    )


@bp.route('/logs')
def logs():
    return redirect(url_for('main.logs_page', page=1))


@bp.route('/logs/clear', methods=['POST'])
def clear_logs():
    deleted_count = LoginAttempt.query.delete()
    db.session.commit()
    flash(f'{deleted_count} log kayıdı temizlendi.', 'success')
    return redirect(url_for('main.logs_page', page=1))


@bp.route('/logs/<int:page>')
def logs_page(page: int):
    per_page = 50
    total_logs = LoginAttempt.query.count()
    total_pages = max(1, (total_logs + per_page - 1) // per_page)

    if page < 1:
        return redirect(url_for('main.logs_page', page=1))
    if page > total_pages and total_logs > 0:
        return redirect(url_for('main.logs_page', page=total_pages))

    attempts = (
        LoginAttempt.query
        .order_by(LoginAttempt.timestamp.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )

    return render_template(
        'logs.html',
        title='Login Logları',
        attempts=attempts,
        page=page,
        per_page=per_page,
        total_logs=total_logs,
        total_pages=total_pages,
    )


@bp.route('/attacker-logs')
def attacker_logs():
    runs = AttackRun.query.order_by(AttackRun.started_at.desc(), AttackRun.id.desc()).all()
    return render_template(
        'attacker_logs.html',
        title='Attacker Logs',
        runs=runs,
    )


@bp.route('/attacker-logs/clear', methods=['POST'])
def clear_attacker_logs():
    event_count = AttackRunEvent.query.delete()
    run_count = AttackRun.query.delete()
    db.session.commit()
    flash(f'{run_count} attack run ve {event_count} event silindi.', 'success')
    return redirect(url_for('main.attacker_logs'))


@bp.route('/blacklist/clear', methods=['POST'])
def clear_blacklist():
    """IP kara listesindeki tüm kaydı siler."""
    deleted = IPBlacklist.query.delete()
    db.session.commit()
    # In-memory fail count'u da sıfırla
    try:
        from app.auth import _ip_fail_count
        _ip_fail_count.clear()
    except Exception:
        pass
    flash(f'IP kara listesi temizlendi ({deleted} kayıt silindi).', 'success')
    return redirect(url_for('main.lab_settings'))


@bp.route('/attacker-logs/<int:run_id>')
def attacker_run_detail(run_id: int):
    run = AttackRun.query.get_or_404(run_id)
    events = (
        AttackRunEvent.query
        .filter_by(attack_run_id=run.id)
        .order_by(AttackRunEvent.attempt_no.asc(), AttackRunEvent.created_at.asc())
        .all()
    )
    defender_logs = (
        LoginAttempt.query
        .filter_by(attack_run_id=run.id)
        .order_by(LoginAttempt.timestamp.asc(), LoginAttempt.id.asc())
        .all()
    )
    return render_template(
        'attacker_run_detail.html',
        title=f'Attack Run #{run.id}',
        run=run,
        events=events,
        defender_logs=defender_logs,
    )


@bp.route('/api/attack-runs/start', methods=['POST'])
def attack_run_start():
    denied = _require_local_api()
    if denied:
        return denied

    payload = request.get_json(silent=True) or {}
    required = [
        'script_name',
        'username',
        'target_url',
        'wordlist_path',
        'wordlist_size',
        'thread_count',
        'delay_seconds',
    ]
    missing = [key for key in required if key not in payload]
    if missing:
        return jsonify({'error': f'eksik alanlar: {", ".join(missing)}'}), 400

    cfg = security_config.get_config()
    run = AttackRun(
        script_name     = str(payload.get('script_name') or 'unknown')[:64],
        username        = str(payload.get('username') or 'unknown')[:64],
        target_url      = str(payload.get('target_url') or '')[:255],
        wordlist_path   = str(payload.get('wordlist_path') or '')[:255],
        wordlist_size   = _coerce_int(payload.get('wordlist_size'), default=0, minimum=0),
        thread_count    = _coerce_int(payload.get('thread_count'), default=1, minimum=1),
        delay_seconds   = _coerce_float(payload.get('delay_seconds'), default=0.0, minimum=0.0),
        security_mode   = cfg.get('mode', 'unknown'),
        rate_limiting   = bool(cfg.get('rate_limiting', False)),
        captcha         = bool(cfg.get('captcha', False)),
        account_lockout = bool(cfg.get('account_lockout', False)),
        ip_blacklist    = bool(cfg.get('ip_blacklist', False)),
        outcome         = 'aborted',
    )
    db.session.add(run)
    db.session.commit()
    return jsonify({'run_id': run.id}), 201


@bp.route('/api/attack-runs/<int:run_id>/events', methods=['POST'])
def attack_run_event(run_id: int):
    denied = _require_local_api()
    if denied:
        return denied

    run = AttackRun.query.get(run_id)
    if run is None:
        return jsonify({'error': 'attack run bulunamadı'}), 404

    payload = request.get_json(silent=True) or {}
    event = AttackRunEvent(
        attack_run_id  = run.id,
        attempt_no     = _coerce_int(payload.get('attempt_no'), default=0, minimum=0),
        thread_id      = _coerce_int(payload.get('thread_id'), default=1, minimum=1),
        password       = str(payload.get('password') or '')[:255],
        status_code    = _coerce_int(payload.get('status_code'), default=0, minimum=0),
        result         = str(payload.get('result') or 'FAIL')[:32],
        elapsed_ms     = _coerce_float(payload.get('elapsed_ms'), default=0.0, minimum=0.0),
        captcha_solved = bool(payload.get('captcha_solved', False)),
    )
    db.session.add(event)
    db.session.commit()
    return jsonify({'ok': True}), 201


@bp.route('/api/attack-runs/<int:run_id>/finish', methods=['POST'])
def attack_run_finish(run_id: int):
    denied = _require_local_api()
    if denied:
        return denied

    run = AttackRun.query.get(run_id)
    if run is None:
        return jsonify({'error': 'attack run bulunamadı'}), 404

    payload = request.get_json(silent=True) or {}
    run.finished_at = datetime.utcnow()
    run.duration_seconds = _coerce_float(payload.get('duration_seconds'), default=0.0, minimum=0.0)
    run.outcome = str(payload.get('outcome') or 'aborted')[:32]
    run.found_password = (str(payload.get('found_password') or '')[:255] or None)
    run.total_attempts = _coerce_int(payload.get('total_attempts'), default=0, minimum=0)
    run.success_count = _coerce_int(payload.get('success_count'), default=0, minimum=0)
    run.blocked_count = _coerce_int(payload.get('blocked_count'), default=0, minimum=0)
    run.rate_limited_count = _coerce_int(payload.get('rate_limited_count'), default=0, minimum=0)
    run.forbidden_count = _coerce_int(payload.get('forbidden_count'), default=0, minimum=0)
    run.error_count = _coerce_int(payload.get('error_count'), default=0, minimum=0)
    db.session.commit()
    return jsonify({'ok': True})


# ─────────────────────────────────────────────────────────────
# LAB AYARLARI
# ─────────────────────────────────────────────────────────────
@bp.route('/lab-settings', methods=['GET', 'POST'])
def lab_settings():
    if request.method == 'POST':
        mode = request.form.get('mode', 'secure')

        if mode == 'custom':
            captcha_on = 'captcha' in request.form
            captcha_type = request.form.get('captcha_type', 'math')
            security_config.apply_profile(
                'custom',
                rate_limiting   = 'rate_limiting'   in request.form,
                captcha         = captcha_on,
                captcha_type    = captcha_type,
                account_lockout = 'account_lockout'  in request.form,
                ip_blacklist    = 'ip_blacklist'      in request.form,
            )
        else:
            security_config.apply_profile(mode)
            captcha_on = security_config.is_enabled('captcha')

        if not security_config.is_enabled('captcha'):
            session.pop('captcha_fail_count', None)
            session.pop('captcha_question',   None)
            session.pop('captcha_answer',     None)

        if mode == 'vulnerable':
            from app.auth import _rate_store, _ip_fail_count
            _rate_store.clear()
            _ip_fail_count.clear()
            # Vulnerable modda kara listeyi de temizle
            IPBlacklist.query.delete()
            db.session.commit()

        labels = {'vulnerable': 'Vulnerable Mode', 'secure': 'Secure Mode', 'custom': 'Custom Mode'}
        flash(f'Güvenlik profili değiştirildi: {labels.get(mode, mode)}', 'success')
        return redirect(url_for('main.lab_settings'))

    cfg = security_config.get_config()
    return render_template('lab_settings.html', title='Lab Ayarları', sec=cfg)


# ─────────────────────────────────────────────────────────────
# ANALYTİCS
# ─────────────────────────────────────────────────────────────
@bp.route('/analytics')
def analytics():
    cfg = security_config.get_config()
    return render_template('analytics.html', title='Analytics', sec=cfg)


@bp.route('/api/analytics')
def api_analytics():
    """
    Chart.js için JSON veri endpoint'i.
    Query param: ?mode=all|vulnerable|secure|custom  (default: all)
    """
    mode_filter = request.args.get('mode', 'all')

    # ── Ham sorgu ─────────────────────────────────────
    q = LoginAttempt.query
    if mode_filter != 'all':
        q = q.filter(LoginAttempt.security_mode == mode_filter)

    all_attempts = q.order_by(LoginAttempt.timestamp.asc()).all()

    # ── Temel sayaçlar ────────────────────────────────
    total   = len(all_attempts)
    success = sum(1 for a in all_attempts if a.success)
    failed  = total - success

    blocked_reasons = {'rate_limited', 'account_locked', 'lockout_triggered',
                       'ip_blocked', 'ip_blacklisted', 'captcha_failed', 'captcha_required'}
    blocked = sum(1 for a in all_attempts if a.reason in blocked_reasons)

    # ── Reason dağılımı (bar chart) ───────────────────
    reason_counts: dict[str, int] = {}
    for a in all_attempts:
        reason_counts[a.reason] = reason_counts.get(a.reason, 0) + 1

    # ── Zaman bazlı (line chart) — son 60 dk, 5'er dk ─
    now        = datetime.utcnow()
    line_bins  = []
    line_lbls  = []
    for i in range(11, -1, -1):
        t_start = now - timedelta(minutes=(i + 1) * 5)
        t_end   = now - timedelta(minutes=i * 5)
        count   = sum(1 for a in all_attempts if t_start <= a.timestamp < t_end)
        line_bins.append(count)
        line_lbls.append(t_end.strftime('%H:%M'))

    # ── Top 5 IP ──────────────────────────────────────
    ip_counts: dict[str, int] = {}
    for a in all_attempts:
        ip_counts[a.ip_address] = ip_counts.get(a.ip_address, 0) + 1
    top_ips = sorted(ip_counts.items(), key=lambda x: x[1], reverse=True)[:5]

    # ── CSV Response Time ─────────────────────────────
    rt_labels, rt_data = [], []
    if os.path.isdir(REPORTS_DIR):
        for fname in sorted(os.listdir(REPORTS_DIR)):
            if not fname.endswith('.csv'):
                continue
            try:
                with open(os.path.join(REPORTS_DIR, fname), newline='', encoding='utf-8') as f:
                    for row in csv.DictReader(f):
                        try:
                            rt_data.append(round(float(row.get('elapsed_ms', 0)), 1))
                            rt_labels.append('')
                        except (ValueError, KeyError):
                            pass
            except Exception:
                pass
    # Son 30 deneme
    rt_labels = [f'#{i+1}' for i in range(len(rt_data[-30:]))]
    rt_data   = rt_data[-30:]

    # ── Aktif blacklist ───────────────────────────────
    active_bl = sum(1 for e in IPBlacklist.query.all() if e.is_active())

    # ── Mod bazlı karşılaştırma istatistikleri ────────
    def mode_stats(m: str) -> dict:
        ats = LoginAttempt.query.filter(LoginAttempt.security_mode == m).all()
        t = len(ats)
        s = sum(1 for a in ats if a.success)
        b = sum(1 for a in ats if a.reason in blocked_reasons)
        return {
            'total':        t,
            'success':      s,
            'failed':       t - s,
            'blocked':      b,
            'success_pct':  round(s / t * 100, 1) if t else 0,
            'blocked_pct':  round(b / t * 100, 1) if t else 0,
        }

    return jsonify({
        'filter': mode_filter,
        'summary': {
            'total':   total,
            'success': success,
            'failed':  failed,
            'blocked': blocked,
            'active_blacklist': active_bl,
            'mode':    security_config.get_mode(),
            'success_pct': round(success / total * 100, 1) if total else 0,
            'blocked_pct': round(blocked / total * 100, 1) if total else 0,
        },
        'pie': {
            'labels': ['Başarılı', 'Başarısız', 'Engellendi'],
            'data':   [success, max(0, failed - blocked), blocked],
        },
        'bar': {
            'labels': list(reason_counts.keys()),
            'data':   list(reason_counts.values()),
        },
        'line': {
            'labels': line_lbls,
            'data':   line_bins,
        },
        'response_time': {
            'labels': rt_labels,
            'data':   rt_data,
        },
        'top_ips': {
            'labels': [ip for ip, _ in top_ips],
            'data':   [cnt for _, cnt in top_ips],
        },
        'comparison': {
            'vulnerable': mode_stats('vulnerable'),
            'secure':     mode_stats('secure'),
            'custom':     mode_stats('custom'),
        },
    })


# ─────────────────────────────────────────────────────────────
# HONEYPOT (BAL KÜPÜ) — Botları Tuzağa Düşür
# ─────────────────────────────────────────────────────────────
@bp.route('/admin-panel-secret')
def honeypot():
    """
    Bu link login sayfasında CSS ile GÖRÜNMEZ yapılmıştır.
    Hiçbir gerçek kullanıcı göremez ya da tıklayamaz.
    Sadece HTML'i tarayan botlar bu linki bulup tıklar.
    Tıklayan IP anında ve süresiz olarak kara listeye alınır.
    """
    from app.models import IPBlacklist
    from app import db
    from datetime import datetime, timedelta

    ip = request.remote_addr or '0.0.0.0'

    # 10 yıl = kalıcı ban
    permanent_ban_until = datetime.utcnow() + timedelta(days=3650)

    entry = IPBlacklist.query.filter_by(ip_address=ip).first()
    if entry is None:
        entry = IPBlacklist(
            ip_address    = ip,
            reason        = 'honeypot_trap — bot detected',
            blocked_until = permanent_ban_until,
        )
        db.session.add(entry)
    else:
        # Zaten varsa süresini kalıcıya uzat
        entry.reason        = 'honeypot_trap — bot detected'
        entry.blocked_until = permanent_ban_until
    db.session.commit()

    # Bota sahte bir 404 döndür, gerçek amacı gizle
    abort(404)
