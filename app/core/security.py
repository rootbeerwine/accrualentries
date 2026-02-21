import base64
import hashlib
import hmac
from cryptography.fernet import Fernet


class TokenCipher:
    def __init__(self, key: str):
        self._fernet = Fernet(key)

    def encrypt(self, value: str) -> str:
        return self._fernet.encrypt(value.encode()).decode()

    def decrypt(self, value: str) -> str:
        return self._fernet.decrypt(value.encode()).decode()


def verify_intuit_webhook_signature(raw_body: bytes, signature: str, verifier_token: str) -> bool:
    digest = hmac.new(verifier_token.encode(), raw_body, hashlib.sha256).digest()
    expected = base64.b64encode(digest).decode()
    return hmac.compare_digest(expected, signature)
