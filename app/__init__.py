import os
from datetime import timezone
from zoneinfo import ZoneInfo
from flask import Flask, render_template
from flask_sqlalchemy import SQLAlchemy
from config import Config
from app import security_config   # güvenlik profili yönetimi

# Veritabanı nesnesi
db = SQLAlchemy()


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    istanbul_tz = ZoneInfo('Europe/Istanbul')

    @app.template_filter('tr_datetime')
    def tr_datetime(dt, fmt='%Y-%m-%d %H:%M:%S'):
        """DB'de UTC tutulan naive datetime'i TR saatine çevirip formatlar."""
        if dt is None:
            return '-'
        if dt.tzinfo is None:
            dt_utc = dt.replace(tzinfo=timezone.utc)
        else:
            dt_utc = dt.astimezone(timezone.utc)
        return dt_utc.astimezone(istanbul_tz).strftime(fmt)

    # instance/ klasörü yoksa oluştur
    instance_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'instance')
    os.makedirs(instance_path, exist_ok=True)

    db.init_app(app)

    # Blueprint kayıtları
    from app.routes import bp as main_bp
    app.register_blueprint(main_bp)

    from app.auth import bp as auth_bp
    app.register_blueprint(auth_bp, url_prefix='/auth')

    # Veritabanını oluştur (Eğer yoksa)
    with app.app_context():
        db.create_all()

    # ── Özel hata sayfaları ────────────────────────────────
    @app.errorhandler(404)
    def not_found(e):
        return render_template('error.html',
                               code=404,
                               title='Sayfa Bulunamadı',
                               message='Aradığınız sayfa mevcut değil veya taşındı.'), 404

    @app.errorhandler(403)
    def forbidden(e):
        return render_template('error.html',
                               code=403,
                               title='Erişim Engellendi',
                               message='Bu sayfaya erişim yetkiniz bulunmuyor.'), 403

    @app.errorhandler(429)
    def too_many_requests(e):
        return render_template('error.html',
                               code=429,
                               title='Çok Fazla İstek',
                               message='Çok fazla deneme yaptınız. Lütfen birkaç saniye bekleyin.'), 429

    @app.errorhandler(500)
    def server_error(e):
        return render_template('error.html',
                               code=500,
                               title='Sunucu Hatası',
                               message='Beklenmedik bir hata oluştu. Lütfen daha sonra tekrar deneyin.'), 500

    return app
