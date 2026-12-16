"""Use the two local chat templates offline. Transfer text and IDs over stdin/stdout only."""

import os
import inspect
import json
import shlex
import subprocess
import uuid

from . import DATA, read, write
from .build_general_anchors import TEXT, check_anchor

MODELS = {
    name: os.getenv(f"OMARCHY_{name.upper()}_DIR", f"/models/{name}")
    for name in ("lfm3", "inkling2", "qwen4")
}
IMAGE = "omarchy-train:trl120"


def encode():
    import hashlib
    import json
    import sys
    from pathlib import Path
    from transformers import AutoTokenizer

    data = json.load(sys.stdin)
    for model in data["models"]:
        directory = Path("/") / model
        tok = AutoTokenizer.from_pretrained(str(directory), local_files_only=True)
        hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.iterdir()}

        def template(messages, generation):
            return list(
                tok.apply_chat_template(
                    messages, tokenize=True, return_dict=False, add_generation_prompt=generation
                )
            )

        rows = []
        for row in data["anchors"]:
            user = dict(role="user", content=row["prompt"])
            assistant = dict(role="assistant", content=row["completion"])
            prompt = template([user], True)
            full = template([user, assistant], False)
            answer = full[len(prompt) :]
            if not prompt or full[: len(prompt)] != prompt or tok.eos_token_id not in answer:
                raise ValueError(f"{model}: template boundary mismatch at {row['seed']}")
            # Never train the next turn's separator after the natural stop.
            answer = answer[: answer.index(tok.eos_token_id) + 1]
            if len(prompt) + len(answer) > 8192 or row["completion"] not in tok.decode(answer):
                raise ValueError(f"{model}: invalid completion at {row['seed']}")
            rows.append(dict(seed=row["seed"], split="train", prompt_ids=prompt, completion_ids=answer))
        counts = {}
        for file, samples in data["episodes"].items():
            lengths = []
            for instruction, actions, observations in samples:
                prefix = len(template([dict(role="user", content=instruction)], True))

                def size(text):
                    return len(tok.encode(text, add_special_tokens=False))

                policy = sum(size(action) + 1 for action in actions)
                suffix = sum(map(size, observations))
                lengths.append([prefix, policy, prefix + policy + suffix])
            counts[file] = lengths
        print(json.dumps(dict(model=model, hashes=hashes, eos=tok.eos_token_id, rows=rows, counts=counts)))


def tokenize(anchors, episodes=None):
    """Mount only the tokenizer inputs. Resolve HF cache symlinks before binding."""
    argv = [
        "docker",
        "run",
        "--rm",
        "--network=none",
        "--runtime=runc",
        "--pull=never",
        "--name=omarchy-anchor-" + uuid.uuid4().hex,
        "--cpus=2",
        "--memory=4g",
        "--read-only",
        "--tmpfs=/tmp:rw,noexec,size=128m",
        "-e",
        "NVIDIA_VISIBLE_DEVICES=void",
        "-e",
        "HF_HUB_OFFLINE=1",
        "-e",
        "TOKENIZERS_PARALLELISM=false",
    ]
    for model, path in MODELS.items():
        for name in ("config.json", "tokenizer.json", "tokenizer_config.json", "chat_template.jinja"):
            argv.extend(["--mount", f"type=bind,src={path}/{name},dst=/{model}/{name},readonly"])
    argv.extend(["--entrypoint=python3", "-i", IMAGE, "-B", "-c", inspect.getsource(encode) + "\nencode()"])
    payload = dict(models=list(MODELS), anchors=anchors, episodes=episodes or {})
    result = subprocess.run(
        ["ssh", "-T", "-oBatchMode=yes", "-oConnectTimeout=8", os.getenv("OMARCHY_HOST", "localhost"), shlex.join(argv)],
        input=json.dumps(payload),
        stdout=subprocess.PIPE,
        text=True,
        timeout=180,
        check=True,
    )
    records = {r["model"]: r for r in map(json.loads, result.stdout.splitlines())}
    if records.keys() != MODELS.keys():
        raise ValueError("missing tokenizer results")
    return records


if __name__ == "__main__":
    anchors = list(read(DATA / TEXT))
    for row in anchors:
        check_anchor(row)
    for model, result in tokenize(anchors).items():
        write(f"train_anchors_{model}.jsonl", result["rows"])
        print(model, len(result["rows"]), result["hashes"])
