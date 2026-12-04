import hashlib
import secrets
import hmac
import json
from pathlib import Path


class Authentication:

    def __init__(self):
        self.filename = Path(__file__).parent / "users.json"
        self.users = self.load_users()
        self.current_user = None

    def load_users(self):
        if self.filename.exists():
            with open(self.filename, "r") as file:
                return json.load(file)

        return {}

    def save_users(self):
        with open(self.filename, "w") as file:
            json.dump(self.users, file, indent=4)

    def hash_password(self, password, salt):
        return hashlib.pbkdf2_hmac(
            "sha256",
            password.encode(),
            bytes.fromhex(salt),
            600000
        ).hex()

    def register(self, username, password):
        if not username.strip() or not password:
            return False

        if username in self.users:
            return False

        salt = secrets.token_hex(16)
        password_hash = self.hash_password(password, salt)

        self.users[username] = {
            "salt": salt,
            "password_hash": password_hash
        }

        self.save_users()
        return True

    def login(self, username, password):
        if self.current_user is not None:
            return False

        if username not in self.users:
            return False

        user = self.users[username]

        password_hash = self.hash_password(
            password, user["salt"]
        )

        if hmac.compare_digest(password_hash, user["password_hash"]):
            self.current_user = username
            return True

        return False

    def logout(self):
        self.current_user = None

    def is_authenticated(self):
        return self.current_user is not None