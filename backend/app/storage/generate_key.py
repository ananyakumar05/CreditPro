"""Print a new Fernet key for DOCUMENT_ENCRYPTION_KEYS.

Usage: python -m app.storage.generate_key
Store the key only in your local .env. Keep a secure backup: files encrypted with a
lost key cannot be recovered.
"""

from cryptography.fernet import Fernet

if __name__ == "__main__":
    print(Fernet.generate_key().decode())
