from app import app, db

# Triggers the metadata builder engine to initialize table schemas safely on startup
with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run()