"""Create the first administrator exactly once: python seed_admin.py"""
from getpass import getpass

from .auth_service import AuthService, ValidationError


def main():
    email = input("Admin email: ").strip()
    password = getpass("Admin password: ")
    confirm = getpass("Confirm admin password: ")

    if password != confirm:
        print("Failed: passwords do not match")
        return

    try:
        AuthService().create_initial_admin(email, password)
    except ValidationError as exc:
        print("Failed:", exc)
        return

    print("Initial admin created successfully.")


if __name__ == "__main__":
    main()
