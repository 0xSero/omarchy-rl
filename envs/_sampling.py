"""Domain-separated deterministic draws. Never ship these keys to a guest."""

from hashlib import blake2b


def _draw(family, seed, tier, key):
    identity = f"{family}:{tier}:{seed}".encode()
    return blake2b(identity, key=key, digest_size=8).digest()


def is_healthy(family, seed, tier):
    return int.from_bytes(_draw(family, seed, tier, b"omarchy-gym-health"), "big") < 2**64 // 5


def opaque_tag(family, seed, tier):
    # Alphabetic identifiers cannot accidentally contain a decimal seed.
    raw = _draw(family, seed, tier, b"omarchy-gym-tag")
    return raw[:5].hex().translate(str.maketrans("0123456789abcdef", "abcdefghijklmnop"))
