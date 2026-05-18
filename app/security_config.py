"""
Güvenlik Profili Yapılandırması
Lab ortamı için basit in-memory config.
"""

# ── Varsayılan profil: Secure ──────────────────────────
_cfg: dict = {
    'mode':             'secure',   # 'vulnerable' | 'secure' | 'custom'
    'rate_limiting':    True,
    'captcha':          True,
    'captcha_type':     'math',     # 'math' | 'recaptcha'
    'account_lockout':  True,
    'ip_blacklist':     True,
}

# ── Profil tanımları ───────────────────────────────────
PROFILES = {
    'vulnerable': {
        'rate_limiting':   False,
        'captcha':         False,
        'captcha_type':    'math',
        'account_lockout': False,
        'ip_blacklist':    False,
    },
    'secure': {
        'rate_limiting':   True,
        'captcha':         True,
        'captcha_type':    'math',
        'account_lockout': True,
        'ip_blacklist':    True,
    },
}


def get_config() -> dict:
    """Mevcut tam yapılandırmayı döndür."""
    return dict(_cfg)


def get_mode() -> str:
    return _cfg['mode']


def is_enabled(feature: str) -> bool:
    """Belirli bir savunma mekanizması aktif mi?"""
    return bool(_cfg.get(feature, True))


def apply_profile(mode: str, **custom_flags):
    """
    Güvenlik profilini uygula.

    mode: 'vulnerable' | 'secure' | 'custom'
    custom_flags: custom modda bireysel flag'ler
        rate_limiting=True|False
        captcha=True|False
        account_lockout=True|False
        ip_blacklist=True|False
    """
    _cfg['mode'] = mode

    if mode in PROFILES:
        _cfg.update(PROFILES[mode])
    elif mode == 'custom':
        for key in ('rate_limiting', 'captcha', 'account_lockout', 'ip_blacklist'):
            if key in custom_flags:
                _cfg[key] = bool(custom_flags[key])
        if 'captcha_type' in custom_flags:
            _cfg['captcha_type'] = str(custom_flags['captcha_type'])


def mode_label() -> str:
    """Görüntüleme için mod etiketi."""
    return {
        'vulnerable': '⚠ VULNERABLE MODE',
        'secure':     '✅ SECURE MODE',
        'custom':     '⚙ CUSTOM MODE',
    }.get(_cfg['mode'], _cfg['mode'].upper())


def mode_css_class() -> str:
    return {
        'vulnerable': 'mode-vulnerable',
        'secure':     'mode-secure',
        'custom':     'mode-custom',
    }.get(_cfg['mode'], '')
