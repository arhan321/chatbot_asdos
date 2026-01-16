from app import create_app

app = create_app()

if __name__ == "__main__":
    # debug=True supaya kalau ada error kelihatan di browser
    app.run(debug=True)