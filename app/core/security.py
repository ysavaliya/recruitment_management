"""Password hashing."""

from pwdlib import PasswordHash

password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Return a hash that is safe to store. The password cannot be read back from it."""
    return password_hasher.hash(password)
