"""The canonical JSON form that every hash in the receipt rides on.

The canonical form is UTF-8, the keys sorted, no spaces around the
separators and the non-ASCII characters kept as they are; the same
payload gives the same bytes on every OS.
"""

import hashlib
import json


def canonical_bytes(payload) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def payload_sha256(payload) -> str:
    return sha256_hex(canonical_bytes(payload))
