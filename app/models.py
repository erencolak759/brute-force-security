from app import db
from datetime import datetime


class User(db.Model):
    __tablename__ = 'users'

    id              = db.Column(db.Integer, primary_key=True)
    username        = db.Column(db.String(64), unique=True, nullable=False)
    # ZAFİYET: Şifreler düz metin (plain text) olarak saklanıyor
    password        = db.Column(db.String(128), nullable=False)

    # Account Lockout alanları
    failed_attempts = db.Column(db.Integer, default=0, nullable=False)
    locked_until    = db.Column(db.DateTime, nullable=True)   # None = kilitli değil

    def is_locked(self) -> bool:
        """Hesap şu an kilitli mi?"""
        if self.locked_until is None:
            return False
        if datetime.utcnow() < self.locked_until:
            return True
        # Süre dolmuşsa kilidi otomatik kaldır ve sayacı sıfırla
        self.failed_attempts = 0
        self.locked_until    = None
        db.session.commit()
        return False

    def seconds_until_unlock(self) -> int:
        """Kilit açılana kadar kalan saniye."""
        if self.locked_until is None:
            return 0
        delta = (self.locked_until - datetime.utcnow()).total_seconds()
        return max(0, int(delta))

    def __repr__(self):
        return f'<User {self.username}>'


class AttackRun(db.Model):
    __tablename__ = 'attack_runs'

    id                 = db.Column(db.Integer, primary_key=True)
    script_name        = db.Column(db.String(64), nullable=False)
    username           = db.Column(db.String(64), nullable=False)
    target_url         = db.Column(db.String(255), nullable=False)
    wordlist_path      = db.Column(db.String(255), nullable=False)
    wordlist_size      = db.Column(db.Integer, nullable=False, default=0)
    thread_count       = db.Column(db.Integer, nullable=False, default=1)
    delay_seconds      = db.Column(db.Float, nullable=False, default=0.0)
    security_mode      = db.Column(db.String(16), nullable=False, default='unknown')
    rate_limiting      = db.Column(db.Boolean, nullable=False, default=False)
    captcha            = db.Column(db.Boolean, nullable=False, default=False)
    account_lockout    = db.Column(db.Boolean, nullable=False, default=False)
    ip_blacklist       = db.Column(db.Boolean, nullable=False, default=False)
    started_at         = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    finished_at        = db.Column(db.DateTime, nullable=True)
    duration_seconds   = db.Column(db.Float, nullable=False, default=0.0)
    outcome            = db.Column(db.String(32), nullable=False, default='aborted')
    found_password     = db.Column(db.String(255), nullable=True)
    total_attempts     = db.Column(db.Integer, nullable=False, default=0)
    success_count      = db.Column(db.Integer, nullable=False, default=0)
    blocked_count      = db.Column(db.Integer, nullable=False, default=0)
    rate_limited_count = db.Column(db.Integer, nullable=False, default=0)
    forbidden_count    = db.Column(db.Integer, nullable=False, default=0)
    error_count        = db.Column(db.Integer, nullable=False, default=0)

    events = db.relationship(
        'AttackRunEvent',
        back_populates='attack_run',
        cascade='all, delete-orphan',
        lazy='select',
    )
    login_attempts = db.relationship(
        'LoginAttempt',
        back_populates='attack_run',
        lazy='select',
    )

    def __repr__(self):
        return f'<AttackRun {self.id} {self.script_name} {self.started_at}>'


class AttackRunEvent(db.Model):
    __tablename__ = 'attack_run_events'

    id             = db.Column(db.Integer, primary_key=True)
    attack_run_id  = db.Column(db.Integer, db.ForeignKey('attack_runs.id'), nullable=False, index=True)
    attempt_no     = db.Column(db.Integer, nullable=False)
    thread_id      = db.Column(db.Integer, nullable=False, default=1)
    password       = db.Column(db.String(255), nullable=False)
    status_code    = db.Column(db.Integer, nullable=False, default=0)
    result         = db.Column(db.String(32), nullable=False)
    elapsed_ms     = db.Column(db.Float, nullable=False, default=0.0)
    captcha_solved = db.Column(db.Boolean, nullable=False, default=False)
    created_at     = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

    attack_run = db.relationship('AttackRun', back_populates='events')

    def __repr__(self):
        return f'<AttackRunEvent run={self.attack_run_id} #{self.attempt_no} {self.result}>'


class LoginAttempt(db.Model):
    __tablename__ = 'login_attempts'

    id                 = db.Column(db.Integer, primary_key=True)
    username           = db.Column(db.String(64), nullable=False)
    attempted_password = db.Column(db.String(255), nullable=False, default='')
    ip_address         = db.Column(db.String(45), nullable=False)
    success            = db.Column(db.Boolean, default=False, nullable=False)
    # Olası reason değerleri:
    #   success | wrong_password | user_not_found | rate_limited
    #   account_locked | lockout_triggered
    #   captcha_required | captcha_failed
    #   ip_blacklisted | ip_blocked
    reason             = db.Column(db.String(32), nullable=False)
    # Deneme yapıldığındaki aktif güvenlik modu: vulnerable | secure | custom
    security_mode      = db.Column(db.String(16), nullable=False, default='unknown')
    attack_run_id      = db.Column(db.Integer, db.ForeignKey('attack_runs.id'), nullable=True, index=True)
    attack_thread_id   = db.Column(db.Integer, nullable=True)
    timestamp          = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    attack_run = db.relationship('AttackRun', back_populates='login_attempts')

    def __repr__(self):
        return (
            f'<LoginAttempt {self.username} | {self.reason} | '
            f'{self.security_mode} | run={self.attack_run_id} | {self.timestamp}>'
        )


class IPBlacklist(db.Model):
    __tablename__ = 'ip_blacklist'

    id            = db.Column(db.Integer, primary_key=True)
    ip_address    = db.Column(db.String(45), unique=True, nullable=False)
    reason        = db.Column(db.String(64), nullable=False, default='too_many_failures')
    blocked_until = db.Column(db.DateTime, nullable=False)
    created_at    = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def is_active(self) -> bool:
        """Kara liste kaydı hâlâ aktif mi?"""
        return datetime.utcnow() < self.blocked_until

    def seconds_remaining(self) -> int:
        """Engel kalkana kadar kalan saniye."""
        delta = (self.blocked_until - datetime.utcnow()).total_seconds()
        return max(0, int(delta))

    def __repr__(self):
        return f'<IPBlacklist {self.ip_address} until={self.blocked_until}>'
