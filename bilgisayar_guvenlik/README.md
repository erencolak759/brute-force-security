# Brute Force Simülasyon Projesi

Bu proje, bir Flask web uygulamasında brute force (kaba kuvvet) saldırılarını simüle etmek ve bu saldırılara karşı korunma yöntemlerini test etmek amacıyla oluşturulmuştur.

## Kurulum

1. Gereksinimleri yükleyin:
   ```bash
   pip install -r requirements.txt
   ```

2. Uygulamayı çalıştırın:
   ```bash
   python run.py
   ```

3. Uygulamaya tarayıcıdan erişin: `http://127.0.0.1:5000`

## Kullanım

- Web arayüzü üzerinden giriş denemeleri yapabilirsiniz.
- `attack/brute_force.py` dosyasını çalıştırarak `wordlist.txt` içerisindeki parolalar ile web uygulamasına otomatik bir brute force saldırısı simüle edebilirsiniz.
