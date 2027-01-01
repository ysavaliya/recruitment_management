"""Creates an admin account. Run it from the project folder: python -m scripts.create_admin"""

import sys
from getpass import getpass

from pydantic import ValidationError

from app.core.database import SessionLocal
from app.core.errors import ConflictError
from app.schemas.auth import SignupRequest
from app.services import user_service


def read_admin_details() -> SignupRequest:
    name = input("Name: ")
    email = input("Email: ")
    # getpass hides the password while it is typed.
    password = getpass("Password (at least 12 characters): ")
    if password != getpass("Repeat the password: "):
        sys.exit("The passwords do not match.")

    try:
        return SignupRequest(name=name, email=email, password=password)
    except ValidationError as error:
        messages = [f"{item['loc'][0]}: {item['msg']}" for item in error.errors()]
        sys.exit("\n".join(messages))


def main() -> None:
    data = read_admin_details()
    with SessionLocal() as db:
        try:
            admin = user_service.create_admin(db, data)
        except ConflictError as error:
            sys.exit(error.message)
        print(f"Admin {admin.email} is ready.")


if __name__ == "__main__":
    main()
