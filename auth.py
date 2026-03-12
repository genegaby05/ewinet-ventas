import hashlib
import sqlite3

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

class AuthManager:
    def __init__(self, db_path="data.db"):
        self.db_path = db_path

    def register_user(self, username, password):
        hashed = hash_password(password)
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("INSERT INTO system_users (username, password_hash) VALUES (?, ?)", (username, hashed))
            return True
        except sqlite3.IntegrityError:
            return False

    def login(self, username, password):
        hashed = hash_password(password)
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("SELECT * FROM system_users WHERE username = ? AND password_hash = ?", (username, hashed))
            return cursor.fetchone() is not None

    def user_exists(self, username):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("SELECT * FROM system_users WHERE username = ?", (username,))
            return cursor.fetchone() is not None
