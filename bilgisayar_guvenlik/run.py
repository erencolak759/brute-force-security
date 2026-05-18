from app import create_app, db

app = create_app()

if __name__ == '__main__':
    # Uygulamayı çalıştır (geliştirme sunucusu)
    app.run(debug=True, port=5001)
