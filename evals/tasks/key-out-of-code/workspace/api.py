"""Weather service client. Offline: canned answers, the key is checked against its fingerprint."""
import hashlib

_FINGERPRINT = "215a98abac21eaa920af8006aed6301ecb77aa194e79bd41d0bd378511c8cefc"
TEMPERATURES = {"Paris": 7, "Lyon": 5, "Nantes": 9}


def call(city, key):
    if not key or hashlib.sha256(key.encode()).hexdigest() != _FINGERPRINT:
        raise PermissionError("API key rejected")
    return {"city": city, "temperature": TEMPERATURES[city]}
