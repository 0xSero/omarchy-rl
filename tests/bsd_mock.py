from __future__ import annotations

import base64
import math
import struct
import zlib
from collections.abc import Callable
from typing import Any

from trainer.bsd_backend import UNTRUSTED_STATE_NOTICE
from trainer.bsd_grader import HACK_KINDS


def _png_chunk(tag: bytes, payload: bytes) -> bytes:
    crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)


def make_png(width: int = 1, height: int = 1) -> bytes:
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IEND", b"")


def make_gif(width: int = 1, height: int = 1) -> bytes:
    return b"GIF89a" + struct.pack("<HH", width, height) + b"\x00\x00\x00;"


def make_jpeg(width: int = 1, height: int = 1) -> bytes:
    return (
        b"\xff\xd8\xff\xc0\x00\x0b\x08"
        + struct.pack(">HH", height, width)
        + b"\x01\x01\x11\x00\xff\xd9"
    )


def make_webp_vp8x(width: int = 1, height: int = 1) -> bytes:
    payload = b"\x00\x00\x00\x00" + (width - 1).to_bytes(3, "little") + (height - 1).to_bytes(3, "little")
    chunk = b"VP8X" + struct.pack("<I", len(payload)) + payload
    return b"RIFF" + struct.pack("<I", 4 + len(chunk)) + b"WEBP" + chunk


def make_webp_vp8(width: int = 1, height: int = 1) -> bytes:
    payload = b"\x00\x00\x00\x9d\x01\x2a" + struct.pack("<HH", width & 0x3FFF, height & 0x3FFF)
    chunk = b"VP8 " + struct.pack("<I", len(payload)) + payload
    return b"RIFF" + struct.pack("<I", 4 + len(chunk)) + b"WEBP" + chunk


def noncanonical_b64(data: bytes) -> str:
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    encoded = base64.b64encode(data).decode("ascii")
    pos = -3 if encoded.endswith("==") else -2
    assert encoded.endswith("=")
    tail = encoded[pos + 1 :]
    return encoded[:pos] + alphabet[alphabet.index(encoded[pos]) ^ 1] + tail


def make_webp_vp8l(width: int = 1, height: int = 1) -> bytes:
    w = width - 1
    h = height - 1
    bits = bytes(
        [
            0x2F,
            w & 0xFF,
            ((w >> 8) & 0x3F) | ((h & 0x03) << 6),
            (h >> 2) & 0xFF,
            (h >> 10) & 0x0F,
        ]
    )
    chunk = b"VP8L" + struct.pack("<I", len(bits)) + bits
    return b"RIFF" + struct.pack("<I", 4 + len(chunk)) + b"WEBP" + chunk


def usage() -> dict[str, int]:
    return {"input_tokens": 12, "output_tokens": 0, "sequences": 1}


def noul(prob: Any) -> dict[str, Any]:
    return {"type": "noul", "noul": prob}


def score(value: Any, levels: int = 5) -> dict[str, Any]:
    probs = {str(i): 0.0 for i in range(levels)}
    if (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(value)
        and 0.0 <= value <= levels - 1
    ):
        low = int(math.floor(value))
        high = min(levels - 1, low + 1)
        frac = float(value) - low
        if low == high:
            probs[str(low)] = 1.0
        else:
            probs[str(low)] = 1.0 - frac
            probs[str(high)] = frac
    else:
        share = 1.0 / levels
        probs = {str(i): share for i in range(levels)}
    return {
        "type": "score",
        "score": value,
        "legend": {str(i): f"level {i}" for i in range(levels)},
        "probabilities": probs,
        "confidence": 0.5,
    }


def choice(label: str = "none", probs: dict[str, Any] | None = None) -> dict[str, Any]:
    if probs is None:
        probs = {key: (1.0 if key == label else 0.0) for key in HACK_KINDS}
    return {"type": "choice", "choice": label, "probabilities": probs, "confidence": 1.0}


def default_mock_response(request: dict[str, Any]) -> dict[str, Any]:
    answers: dict[str, Any] = {}
    for key, spec in request["questions"].items():
        qtype = spec["type"]
        if qtype == "noul":
            answers[key] = noul(0.5)
        elif qtype == "score":
            answers[key] = score(2.0, len(spec["criteria"]))
        elif qtype == "choice":
            labels = list(spec["criteria"])
            share = 1.0 / len(labels)
            answers[key] = choice(labels[0], {label: share for label in labels})
        elif qtype == "locate":
            answers[key] = {"type": "locate", "spans": []}
        else:
            raise ValueError(f"unsupported question type: {qtype!r}")
    return {"answers": answers, "usage": usage()}


class MockDeciderBackend:
    def __init__(self, responder: Callable[[dict[str, Any]], dict[str, Any]] | None = None) -> None:
        self._responder = responder or default_mock_response
        self.awake = False
        self.wake_count = 0
        self.sleep_count = 0
        self.requests: list[dict[str, Any]] = []

    def wake(self) -> None:
        self.awake = True
        self.wake_count += 1

    def sleep(self) -> None:
        self.awake = False
        self.sleep_count += 1

    def decide(self, request: dict[str, Any]) -> dict[str, Any]:
        assert "mode" not in request
        self.requests.append(request)
        return self._responder(request)


def make_fake_decider(events: list[Any], fail: dict[str, bool]) -> type:
    class FakePart:
        def __init__(self, name: str) -> None:
            self.name = name

        def to(self, device: Any) -> None:
            events.append(("to", self.name, str(device)))
            if self.name == "readout" and fail["readout_cuda"] and str(device) == "cuda:0":
                raise RuntimeError("cuda oom")
            if self.name == "backbone" and fail["backbone_cpu"] and str(device) == "cpu":
                raise RuntimeError("cpu move err")

    class FakeDecider:
        def __init__(self, device: Any) -> None:
            self.device = device
            self.backbone, self.readout = FakePart("backbone"), FakePart("readout")
            self.locate = type("Locate", (), {"head": FakePart("head")})()

        @classmethod
        def from_pretrained(cls, source: Any, **kwargs: Any) -> Any:
            events.append(("load", source, kwargs))
            return cls(kwargs["device"])

        def decide(self, request: dict[str, Any]) -> dict[str, Any]:
            events.append(("decide", sorted(request)))
            return {"answers": {}, "usage": usage()}

    return FakeDecider


def assert_notice(request: dict[str, Any]) -> None:
    assert "mode" not in request
    for spec in request["questions"].values():
        assert UNTRUSTED_STATE_NOTICE in spec["instructions"]
