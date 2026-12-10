"""Encrypts GitHub tokens before they reach the database (Fernet: AES plus an integrity check).

If someone copies the database, the tokens are useless without TOKEN_ENCRYPTION_KEY, which
lives only in the server's environment.
"""

from cryptography.fernet import Fernet, InvalidToken


class TokenCipher:
    def __init__(self, key: str) -> None:
        if not key:
            raise RuntimeError(
                "TOKEN_ENCRYPTION_KEY is not set. Generate one with: python -c "
                '"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"'
            )
        self._fernet = Fernet(key.encode())

    def encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode()).decode()

    def decrypt(self, ciphertext: str) -> str:
        try:
            return self._fernet.decrypt(ciphertext.encode()).decode()
        except InvalidToken as exc:
            # Happens if the key changed: the stored tokens can no longer be read.
            raise ValueError("Stored token could not be decrypted") from exc
