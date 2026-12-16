"""Export standard PEFT LoRA into a fresh serving checkpoint without decoding packed experts."""

import argparse
import hashlib
import json
import math
import re
import shutil
import tempfile
from pathlib import Path

import torch
from safetensors import safe_open
from safetensors.torch import load_file


def _adapter(path):
    cfg = json.loads((path / "adapter_config.json").read_text())
    rank, alpha = cfg.get("r"), cfg.get("lora_alpha")
    if (
        type(rank) is not int
        or rank <= 0
        or type(alpha) not in (int, float)
        or not math.isfinite(alpha)
        or alpha <= 0
    ):
        raise ValueError("invalid LoRA rank/alpha")
    if (
        cfg.get("peft_type", "LORA") != "LORA"
        or cfg.get("bias", "none") != "none"
        or any(
            cfg.get(k)
            for k in (
                "use_dora",
                "use_rslora",
                "fan_in_fan_out",
                "lora_bias",
                "rank_pattern",
                "alpha_pattern",
                "modules_to_save",
            )
        )
    ):
        raise ValueError("only standard uniform LoRA is supported")
    pairs = {}
    for key, tensor in load_file(path / "adapter_model.safetensors").items():
        match = re.fullmatch(
            r"(.+)\.lora_([AB])(?:\.default)?\.weight", key.removeprefix("base_model.model.")
        )
        if (
            not match
            or tensor.ndim != 2
            or not tensor.is_floating_point()
            or not torch.isfinite(tensor).all()
        ):
            raise ValueError(f"invalid adapter tensor {key}")
        name, side = match.groups()
        pair = pairs.setdefault(name, {})
        if side in pair or tensor.shape[0 if side == "A" else 1] != rank:
            raise ValueError(f"duplicate or rank mismatch: {key}")
        pair[side] = tensor.float()
    if not pairs or any(pair.keys() != {"A", "B"} for pair in pairs.values()):
        raise ValueError("missing LoRA A/B tensors")
    return pairs, alpha / rank, cfg.get("target_modules")


def _check_targets(pairs, targets, key_map, keys):
    # A missing entire pair is invisible to A/B pairing. Expand PEFT regex and
    # suffix targets against the checkpoint or the supplied HF module inventory.
    if not targets:
        return
    names = set(key_map) if key_map is not None else {k[:-7] for k in keys if k.endswith(".weight")}
    if key_map is None:
        for i in range(24):
            for kind in ("q", "v"):
                name = f"model.language_model.layers.{i}.self_attn.{kind}_proj.linear"
                if _key(name, None, keys) in keys:
                    names.add(name)
    if isinstance(targets, str):
        expected = {n for n in names if re.fullmatch(targets, n)}
    else:
        expected = set()
        for target in targets:
            matches = {n for n in names if n == target or n.endswith("." + target)}
            if not matches:
                raise ValueError(f"unknown adapter target: {target}")
            expected.update(matches)
    if expected != pairs.keys():
        raise ValueError("missing or unexpected adapter target")


def _key(name, key_map, keys):
    if key_map is not None:
        key = key_map.get(name)
        if isinstance(key, (list, tuple)) and len(key) == 2 and key[1] == "same":
            key = key[0]
        if not isinstance(key, str):
            raise ValueError(f"missing or unsupported mapping for {name}")
        return key
    identity = name + ".weight"
    match = re.fullmatch(r"model\.language_model\.layers\.(\d+)\.self_attn\.([qv])_proj\.linear", name)
    if identity in keys or not match:
        return identity
    projection = "wq_du" if match[2] == "q" else "wv_dv"
    return f"model.llm.layers.{match[1]}.attn.{projection}.weight"


@torch.autocast("cpu", enabled=False)
def _patch(src, dst, updates, scale):
    # Preserve the exact header, metadata, offsets and all packed NVFP4/MXFP8 bytes.
    stats = {}
    with safe_open(src, framework="pt") as weights, dst.open("r+b") as out:
        length = int.from_bytes(out.read(8), "little")
        entries = json.loads(out.read(length))
        for key, pair in updates.items():
            w = weights.get_tensor(key)
            a, b = pair["A"], pair["B"]
            if w.dtype != torch.bfloat16 or w.shape != (b.size(0), a.size(1)):
                raise ValueError(f"expected matching bf16 projection: {key}")
            merged = (w.float() + (b @ a) * scale).bfloat16()
            if not torch.isfinite(merged).all():
                raise ValueError(f"nonfinite merged weights: {key}")
            delta = (merged.float() - w.float()).abs()
            data = merged.contiguous().view(torch.uint8).numpy().tobytes()
            start, end = entries[key]["data_offsets"]
            if end - start != len(data):
                raise ValueError(f"invalid offsets: {key}")
            out.seek(8 + length + start)
            out.write(data)
            stats[key] = dict(
                shard=src.name,
                sha256=hashlib.sha256(data).hexdigest(),
                max_abs_delta=delta.max().item(),
                mean_abs_delta=delta.mean().item(),
            )
    with safe_open(dst, framework="pt") as saved:
        for key, info in stats.items():
            if hashlib.sha256(saved.get_tensor(key).view(torch.uint8).numpy()).hexdigest() != info["sha256"]:
                raise ValueError(f"failed readback: {key}")
    return stats


def merge_export(base_dir, adapter_dir, output_dir, *, key_map=None):
    """key_map accepts module -> key, module -> [key, "same"], or a JSON path."""
    base, adapter, out = map(lambda p: Path(p).resolve(), (base_dir, adapter_dir, output_dir))
    if (
        out.exists()
        or out.is_relative_to(base)
        or out.is_relative_to(adapter)
        or Path(output_dir).is_symlink()
    ):
        raise ValueError("output must be a new directory outside the inputs")
    pairs, scale, targets = _adapter(adapter)
    if isinstance(key_map, (str, Path)):
        key_map = json.loads(Path(key_map).read_text())
    shards = sorted(base.glob("*.safetensors"))
    keys = {}
    for shard in shards:
        with safe_open(shard, framework="pt") as weights:
            for key in weights.keys():
                if key in keys:
                    raise ValueError(f"duplicate checkpoint key: {key}")
                keys[key] = shard
    _check_targets(pairs, targets, key_map, keys)
    updates = {}
    for name, pair in pairs.items():
        key = _key(name, key_map, keys)
        if key not in keys or key in updates:
            raise ValueError(f"missing or duplicate destination: {key}")
        updates[key] = pair

    manifest = dict(patched={}, shards={}, scale=scale)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "checkpoint"
        shutil.copytree(base, stage, ignore=shutil.ignore_patterns(".git", ".cache"))
        for shard in shards:
            dst = stage / shard.name
            changes = {k: v for k, v in updates.items() if keys[k] == shard}
            if changes:
                dst.chmod(dst.stat().st_mode | 0o200)
                manifest["patched"].update(_patch(shard, dst, changes, scale))
            with dst.open("rb") as file:
                manifest["shards"][dst.name] = hashlib.file_digest(file, "sha256").hexdigest()
        (stage / "export_manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n")
        stage.rename(out)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base_dir")
    parser.add_argument("adapter_dir")
    parser.add_argument("output_dir")
    parser.add_argument("--key-map")
    merge_export(**vars(parser.parse_args()))
