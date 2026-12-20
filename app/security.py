from __future__ import annotations

import hashlib
import hmac
import secrets


def hash_owner_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def hash_client_ip(ip: str, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), ip.encode("utf-8"), hashlib.sha256).hexdigest()


def new_owner_key() -> str:
    return "wpk_" + secrets.token_urlsafe(32)

