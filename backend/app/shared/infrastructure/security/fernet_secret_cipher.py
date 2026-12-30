import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.shared.domain.errors import BusinessRuleViolation
from app.shared.domain.services.secret_cipher import SecretCipher, SecretUnreadable


class FernetSecretCipher(SecretCipher):
    def __init__(self, key: str):
        """`key` is any long random text; without one, nothing can be saved or read."""
        digest = hashlib.sha256(key.encode()).digest()
        self._fernet = Fernet(base64.urlsafe_b64encode(digest)) if key else None

    def encrypt(self, secret: str) -> str:
        if self._fernet is None:
            raise BusinessRuleViolation(
                "Le serveur n'a pas de clé de chiffrement (ENCRYPTION_KEY) : rien n'a été enregistré"
            )
        return self._fernet.encrypt(secret.encode()).decode()

    def decrypt(self, encrypted: str) -> str:
        if self._fernet is None:
            raise SecretUnreadable
        try:
            return self._fernet.decrypt(encrypted.encode()).decode()
        except InvalidToken as error:
            raise SecretUnreadable from error
