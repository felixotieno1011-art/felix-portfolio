import getpass

from app.admin import create_admin
from app.database import initialize_database

initialize_database()
username = input("Admin username: ").strip()
password = getpass.getpass("Admin password: ")

if len(password) < 10:
    raise SystemExit("Use a password of at least 10 characters.")

print("Admin created." if create_admin(username, password) else "That username already exists.")
