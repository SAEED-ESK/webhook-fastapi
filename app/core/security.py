import hmac
import hashlib


def sign_payload(secret: str, timestamp: int, body: bytes) -> str:
    message = str(timestamp).encode() + b"." + body

    signature = hmac.new(
        secret.encode("utf-8"),
        message,
        hashlib.sha256,
    ).hexdigest()

    return signature