from __future__ import annotations

import base64
import binascii
import errno
import os
import stat
import struct
import unicodedata
from pathlib import Path
from typing import Any

_DISALLOWED_CATEGORIES = frozenset({"Cc", "Cf", "Zl", "Zp"})
_MAX_IMAGE_REF_CHARS = 4096
_ALLOWED_DATA_IMAGE_TYPES = frozenset({"png", "jpeg", "jpg", "gif", "webp"})
_JPEG_SOF_MARKERS = frozenset(
    {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
)


def _png_size(data: bytes) -> tuple[int, int] | None:
    if len(data) < 33 or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return None
    if struct.unpack(">I", data[8:12])[0] != 13 or data[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", data[16:24])


def _gif_size(data: bytes) -> tuple[int, int] | None:
    if len(data) < 10 or data[:6] not in (b"GIF87a", b"GIF89a"):
        return None
    return struct.unpack("<HH", data[6:10])


def _jpeg_size(data: bytes) -> tuple[int, int] | None:
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None
    pos = 2
    length = len(data)
    while pos < length:
        if data[pos] != 0xFF:
            return None
        while pos < length and data[pos] == 0xFF:
            pos += 1
        if pos >= length:
            return None
        marker = data[pos]
        pos += 1
        if marker == 0x01 or 0xD0 <= marker <= 0xD7:
            continue
        if marker in (0xD8, 0xD9, 0xDA):
            return None
        if pos + 2 > length:
            return None
        seg_len = struct.unpack(">H", data[pos : pos + 2])[0]
        if seg_len < 2 or pos + seg_len > length:
            return None
        if marker in _JPEG_SOF_MARKERS:
            if seg_len < 7:
                return None
            height, width = struct.unpack(">HH", data[pos + 3 : pos + 7])
            return width, height
        pos += seg_len
    return None


def _webp_size(data: bytes) -> tuple[int, int] | None:
    if len(data) < 25 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        return None
    riff_size = struct.unpack("<I", data[4:8])[0]
    if riff_size < 17 or riff_size + 8 > len(data):
        return None
    chunk = data[12:16]
    chunk_size = struct.unpack("<I", data[16:20])[0]
    if chunk_size + 20 > riff_size + 8:
        return None
    if chunk == b"VP8X" and chunk_size >= 10 and len(data) >= 30:
        width = 1 + int.from_bytes(data[24:27], "little")
        height = 1 + int.from_bytes(data[27:30], "little")
        return width, height
    if chunk == b"VP8L" and chunk_size >= 5 and len(data) >= 25 and data[20] == 0x2F:
        b0, b1, b2, b3 = data[21:25]
        width = 1 + (((b1 & 0x3F) << 8) | b0)
        height = 1 + (((b3 & 0x0F) << 10) | (b2 << 2) | ((b1 & 0xC0) >> 6))
        return width, height
    if chunk == b"VP8 " and chunk_size >= 10 and len(data) >= 30 and data[23:26] == b"\x9d\x01\x2a":
        width = struct.unpack("<H", data[26:28])[0] & 0x3FFF
        height = struct.unpack("<H", data[28:30])[0] & 0x3FFF
        return width, height
    return None


def _image_info(data: bytes) -> tuple[str, int, int] | None:
    for mime, parser in (
        ("png", _png_size),
        ("jpeg", _jpeg_size),
        ("gif", _gif_size),
        ("webp", _webp_size),
    ):
        size = parser(data)
        if size is not None:
            return mime, size[0], size[1]
    return None


def _encode_checked_image(data: bytes, idx: int, max_image_bytes: int, max_pixels: int) -> tuple[str, str]:
    if len(data) == 0 or len(data) > max_image_bytes:
        raise ValueError(f"images[{idx}] size out of bounds")
    info = _image_info(data)
    if info is None:
        raise ValueError(f"images[{idx}] bytes are not a supported image format")
    mime, width, height = info
    if width < 1 or height < 1 or width * height > max_pixels:
        raise ValueError(f"images[{idx}] dimensions {width}x{height} exceed max_pixels {max_pixels}")
    encoded = base64.b64encode(data).decode("ascii")
    return mime, f"data:image/{mime};base64,{encoded}"


def _validate_data_image_uri(uri: str, idx: int, max_image_bytes: int, max_pixels: int) -> str:
    max_uri_chars = ((max_image_bytes + 2) // 3) * 4 + 64
    if len(uri) > max_uri_chars:
        raise ValueError(f"images[{idx}] data URI exceeds size bound")
    header, sep, payload = uri.partition(",")
    if not sep or not payload:
        raise ValueError(f"images[{idx}] data URI is malformed")
    lower_header = header.lower()
    if not lower_header.startswith("data:image/") or not lower_header.endswith(";base64"):
        raise ValueError(f"images[{idx}] must use data:image/<type>;base64,")
    subtype = lower_header[len("data:image/") : -len(";base64")]
    if subtype not in _ALLOWED_DATA_IMAGE_TYPES:
        raise ValueError(f"images[{idx}] has unsupported image mime subtype {subtype!r}")
    try:
        decoded = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError(f"images[{idx}] contains invalid base64 image data") from exc
    if len(decoded) == 0 or len(decoded) > max_image_bytes:
        raise ValueError(f"images[{idx}] decoded size out of bounds")
    info = _image_info(decoded)
    if info is None:
        raise ValueError(f"images[{idx}] decoded bytes are not a supported image format")
    detected, width, height = info
    if width < 1 or height < 1 or width * height > max_pixels:
        raise ValueError(f"images[{idx}] dimensions {width}x{height} exceed max_pixels {max_pixels}")
    expected = "jpeg" if subtype == "jpg" else subtype
    if detected != expected:
        raise ValueError(f"images[{idx}] data URI mime {subtype!r} does not match {detected!r}")
    return f"data:image/{detected};base64,{base64.b64encode(decoded).decode('ascii')}"


def _match_allowed_root(raw_abs: Path, allowed_image_dirs: tuple[str, ...], idx: int) -> tuple[Path, tuple[str, ...]]:
    for root in allowed_image_dirs:
        root_path = Path(root)
        resolved_root = root_path.resolve(strict=False)
        for base in (root_path, resolved_root):
            try:
                rel = raw_abs.relative_to(base)
                return resolved_root, rel.parts
            except ValueError:
                continue
    raise ValueError(f"images[{idx}] path is outside allowed_image_dirs")


def _read_allowed_file(resolved_root: Path, parts: tuple[str, ...], idx: int, max_image_bytes: int) -> bytes:
    if not parts:
        raise ValueError(f"images[{idx}] must be a regular file")
    try:
        dir_fd = os.open(resolved_root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError as exc:
        raise ValueError(f"images[{idx}] allowed_image_dirs entry cannot be opened") from exc
    leaf_fd: int | None = None
    try:
        for part in parts[:-1]:
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=dir_fd)
            os.close(dir_fd)
            dir_fd = next_fd
        leaf_fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dir_fd)
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise ValueError(f"images[{idx}] symlink paths are not allowed") from exc
        raise ValueError(f"images[{idx}] path cannot be opened safely") from exc
    finally:
        os.close(dir_fd)
    try:
        st = os.fstat(leaf_fd)
        if not stat.S_ISREG(st.st_mode):
            raise ValueError(f"images[{idx}] must be a regular file")
        if st.st_size <= 0 or st.st_size > max_image_bytes:
            raise ValueError(f"images[{idx}] size out of bounds")
        with os.fdopen(leaf_fd, "rb", closefd=False) as fh:
            return fh.read(max_image_bytes + 1)
    finally:
        os.close(leaf_fd)


def _validate_image(
    img: Any,
    idx: int,
    max_image_bytes: int,
    max_pixels: int,
    allowed_image_dirs: tuple[str, ...],
) -> str:
    if isinstance(img, (bytes, bytearray)):
        _, canonical = _encode_checked_image(bytes(img), idx, max_image_bytes, max_pixels)
        return canonical
    if not isinstance(img, str):
        raise TypeError(f"images[{idx}] must be bytes or str")
    if not img.strip():
        raise ValueError(f"images[{idx}] must be non-empty")
    if any(unicodedata.category(ch) in _DISALLOWED_CATEGORIES for ch in img):
        raise ValueError(f"images[{idx}] contains disallowed control characters")
    if img.lower().startswith("data:"):
        return _validate_data_image_uri(img, idx, max_image_bytes, max_pixels)
    if "://" in img:
        raise ValueError(f"images[{idx}] remote and file URI schemes are not allowed")
    if len(img) > _MAX_IMAGE_REF_CHARS:
        raise ValueError(f"images[{idx}] exceeds max length {_MAX_IMAGE_REF_CHARS}")
    if ".." in img.replace("\\", "/").split("/"):
        raise ValueError(f"images[{idx}] must not contain path traversal segments")
    if not allowed_image_dirs:
        raise ValueError(f"images[{idx}] local path requires allowed_image_dirs")
    candidate_raw = Path(img)
    raw_abs = candidate_raw if candidate_raw.is_absolute() else Path.cwd() / candidate_raw
    resolved_root, parts = _match_allowed_root(raw_abs, allowed_image_dirs, idx)
    raw = _read_allowed_file(resolved_root, parts, idx, max_image_bytes)
    _, canonical = _encode_checked_image(raw, idx, max_image_bytes, max_pixels)
    return canonical
