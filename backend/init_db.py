from app import app, siapkan_database

with app.app_context():
    siapkan_database()
