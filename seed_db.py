import os
from app import create_app, db
from app.models import User

# 'instance/' klasörü yoksa oluştur
os.makedirs(os.path.join(os.path.dirname(__file__), 'instance'), exist_ok=True)

app = create_app()

with app.app_context():
    # Tabloları sıfırdan oluştur — yeni model değişikliklerini DB'ye yansıtır
    db.drop_all()
    db.create_all()
    print("[+] Tüm tablolar yeniden oluşturuldu.")
    print("    ✓ users")
    print("    ✓ login_attempts")
    print("    ✓ ip_blacklist   ← YENİ")

    # Admin kullanıcısı oluştur
    admin = User(username='admin', password='admin123')
    db.session.add(admin)
    db.session.commit()
    print("[+] Test kullanıcısı oluşturuldu!")
    print("    Kullanıcı adı : admin")
    print("    Şifre         : admin123")
    print("[✓] Veritabanı hazır: instance/app.db")
