# Brute Force Simülasyon Projesi

Bu proje, bir Flask web uygulamasında brute force (kaba kuvvet) saldırılarını simüle etmek ve bu saldırılara karşı korunma yöntemlerini test etmek amacıyla oluşturulmuştur.

## Kurulum (Sıfırdan)

Projeyi kendi bilgisayarınızda çalıştırmak için aşağıdaki adımları sırasıyla uygulayın:

1. **Sanal Ortam (Virtual Environment) Oluşturun:**
   Projeye özel bağımlılıkları izole etmek için bir sanal ortam oluşturun.
   ```bash
   python3 -m venv venv
   ```

2. **Sanal Ortamı Aktifleştirin:**
   * **Mac / Linux için:**
     ```bash
     source venv/bin/activate
     ```
   * **Windows için:**
     ```bash
     venv\Scripts\activate
     ```

3. **Gerekli Kütüphaneleri Yükleyin:**
   Sanal ortam aktifken projenin ihtiyaç duyduğu kütüphaneleri kurun.
   ```bash
   pip install -r requirements.txt
   ```

## Projeyi Çalıştırma

Kurulumu tamamladıktan sonra web uygulamasını başlatmak için:

```bash
python run.py
```

Uygulama başladığında tarayıcınızdan şu adrese giderek arayüze erişebilirsiniz:
👉 `http://127.0.0.1:5001`

## Saldırı Senaryoları (Simülasyonlar)

Web uygulaması arka planda çalışırken (`python run.py` aktifken), **yeni bir terminal penceresi açarak** (sanal ortamı aktifleştirmeyi unutmayın) aşağıdaki saldırı scriptlerini test edebilirsiniz. Hedeflenen parolalar `attack/wordlist.txt` dosyasından okunur.

### 1. Temel Brute Force Saldırısı (`brute_force.py`)
Tekil olarak, sırayla giriş denemeleri yapan temel scripttir.

```bash
python attack/brute_force.py
```

### 2. Gelişmiş / Paralel Brute Force Saldırısı (`threaded_brute_force.py`)
Aynı anda birden fazla işlem (thread) yürüterek saldırıyı hızlandıran ve hedef sistemdeki **basit CAPTCHA korumasını otomatik olarak aşabilen** gelişmiş scripttir.

**Varsayılan Ayarlarla Kullanım:**
*(3 thread, 0.05 sn gecikme ve 'admin' kullanıcısı ile başlar)*
```bash
python attack/threaded_brute_force.py
```

**Özelleştirilmiş Ayarlarla Kullanım:**
```bash
# 5 paralel işlem (thread) ile çalıştırmak için:
python attack/threaded_brute_force.py --threads 5

# Her deneme arasına 0.5 saniye gecikme eklemek için (Rate Limit aşmak için kullanılabilir):
python attack/threaded_brute_force.py --delay 0.5

# Hedef kullanıcıyı 'root' olarak belirlemek için:
python attack/threaded_brute_force.py --user root

# Tüm parametreleri birlikte kullanmak için:
python attack/threaded_brute_force.py --threads 4 --delay 0.2 --user admin
```
