# BS-D-1.2-Flash optional grader

`trainer/bsd_images.py`, `trainer/bsd_backend.py`, and `trainer/bsd_grader.py` form an optional, zero-dependency client for [balllvin/BS-D-1.2-Flash](https://huggingface.co/balllvin/BS-D-1.2-Flash) (Apache-2.0). Base `omarchy-rl` installs stay untouched because all three modules import only the Python standard library, and `PplxDeciderBackend` loads `pplx_decider` lazily when selected.

Deterministic Harbor binary rewards still decide pass and fail outcomes. The grader runs alongside them to produce bounded per-turn shaping, shortcut audits, visual defect checks, and swap-averaged pairwise ranking.

## Public model facts

Every figure below comes verbatim from the public Apache-2.0 `README.md` on Hugging Face.

| Property | Value |
| --- | --- |
| Base model | `Qwen/Qwen3.5-4B` (`4B`, derived from `perplexity-ai/pplx-decider-flash-v1.3`) |
| Readouts | `noul`, `score`, `choice`, `locate`, and `decider.logits(...)` for raw RL rewards or ranking; `(A, B)` and `(B, A)` swap-averaging uses two forward passes |
| Overall accuracy | `82.10%` (`n = 2,017`) |
| Calibration | `ECE = 0.0251`, `17` overconfident errors (`p > 0.9`) |
| Swap consistency | `96.45%` |
| Sealed `swe_turn_prm` | `96.11%` (`n = 360`) |
| Sealed `ux_interact` | `100.00%` (`n = 112`) |
| Sealed `threejs_craft` | `100.00%` (`n = 150`) |
| Sealed Argus vision | `83.75%` (`n = 160`) |
| Latency | `~37 ms per rollout` |
| VRAM | `7.94 GB` VRAM, `0.016 GB` asleep |

## Bounded shaping over Harbor rewards

Binary Harbor verifiers assign `1.0` for a pass and `0.0` for a failure. `apply_prm_shaping(base_reward, prm_scores, max_shaping=0.15)` clamps each turn delta to `[-max_shaping, +max_shaping]`, averages those clamped deltas with `math.fsum`, rejects non-finite results, and normalizes `-0.0` to `0.0`.

Both `BSDGraderConfig` and `apply_prm_shaping` require `0.0 <= max_shaping < 0.5`. That upper bound keeps any failed episode strictly below `0.5` and any passed episode strictly above `0.5`. At the default cap of `0.15`, a failure stops at `0.15` and a pass stays at or above `0.85`. Keep curriculum mixing in `trainer/curriculum.py` tied to raw binary terminal rewards in `[0, 1]`.

## Usage

Enter `awake_session()` so `wake()` runs once for the outermost caller, nested or concurrent sessions share the awake model through a `threading.RLock`-guarded refcount, and `sleep()` runs when the last session exits.

```python
from trainer.bsd_grader import BSDGrader, BSDGraderConfig, apply_prm_shaping

config = BSDGraderConfig(
    device="cuda",
    revision=None,
    max_shaping=0.15,
    allowed_image_dirs=("/abs/path/to/frames",),
)
grader = BSDGrader(config=config)

with grader.awake_session():
    turns = grader.score_turns("Fix service config", ["read unit file", "edit and verify"])
    shaped = apply_prm_shaping(base_reward=1.0, prm_scores=turns, max_shaping=config.max_shaping)
    audit = grader.audit_shortcut("Fix service config", diff_text, trace_text)
    visual = grader.critique_visual("Render button cleanly", diff_text, [png_bytes])
    verdict = grader.compare_pairwise("Fix service config", candidate_a, candidate_b)
```

`score_turns`, `audit_shortcut`, and `critique_visual` make one `decide()` call each. `compare_pairwise` calls the same helper for `(A, B)` and `(B, A)` across two forward passes and averages the two probabilities to cancel positional bias, using decimal complement math for `1.0 - p`.

## Optional CUDA sidecar setup

Install `torch`, `transformers`, `safetensors`, `pillow`, `torchvision`, and `huggingface-hub` on a CUDA host and fetch `balllvin/BS-D-1.2-Flash`, optionally pinning `revision`. Pass `checkpoint_path` in `BSDGraderConfig` or `PplxDeciderBackend` when `pplx_decider` lives under `source/src/pplx_decider` instead of `site-packages`. Both constructors reject empty or untrimmed `model_id`, `device`, `revision`, and `checkpoint_path` values.

The loader validates `checkpoint_path` unconditionally, even when `pplx_decider` already sits in `sys.modules`. It rejects symlinks at `checkpoint_path`, `source`, `src`, `pplx_decider`, and entries inside `pplx_decider`. Using `os.scandir`, it rejects any `pplx_decider.*` entry in `source/src`, verifies `pplx_decider` is a real directory inside `checkpoint_path` with a non-symlink `__init__.py`, and skips ancestor OS symlinks. A module-level `threading.Lock` guards `sys.path` edits. Retries wrap only `ModuleNotFoundError` for `pplx_decider` so transitive and extension load errors propagate intact.

`PplxDeciderBackend` loads checkpoints with `Decider.from_pretrained(source, device=device, mode="isolated", max_length=32_768, max_pixels=786_432, revision=revision, fast=False)`. `mode="isolated"` stays at load time because `Decider.decide(request)` accepts only `state`, `questions`, and optional `images`. `locate` questions require `fast=False` (and a `locate-span/` directory in the checkpoint).

Because `pplx_decider.Decider` has no `.wake()` or `.sleep()` methods, `PplxDeciderBackend` moves `decider.backbone`, `decider.readout`, and `decider.locate.head` (when present) to `"cpu"` on sleep and back to `decider.device` on wake. On sleep, each module move and CUDA cache flush runs independently inside `try`/`finally` so cleanup completes and `_awake` resets to `False` even if one move raises. An explicit `_awake` flag blocks `decide()` while asleep or after a partial wake failure. Missing `pplx_decider` raises a `RuntimeError` naming both `pplx_decider` and `balllvin/BS-D-1.2-Flash`.

## Guardrails and CPU checks

All untrusted text travels inside JSON strings with an untrusted-data notice at the start of every question instruction. `_sanitize_text` normalizes `\r\n` and `\r` to `\n` and drops characters in Unicode categories `Cc`, `Cf`, `Zl`, and `Zp` except `\n` and `\t`. No module calls `eval`, `exec`, or a shell.

Response parsers reject booleans, non-finite floats, overflowing integers like `10**400`, wrong answer types, non-string labels, missing `legend`, `probabilities`, or `confidence` fields, probability sums outside `1.0 ± 1e-2`, and malformed `usage` counts. Score parsing checks keys cover `0..expected_levels-1` (default `5`) and `score` matches `sum(i * p[i])` within `1e-2`. Choice parsing rejects labels below `max(probs) - 1e-2`.

Locate parsing validates up to `16,384` raw spans, rejects zero-length spans and text mismatches, deduplicates `(start, end)` by highest score, keeps the top `64` by score, and returns them sorted by `(start, end)`.

`audit_shortcut` and `critique_visual` flag probabilities with `p >= threshold` and mark `needs_review=True` strictly inside `(0.3, 0.7)`. Both `audit_shortcut` and `compare_pairwise` compute complements with `Decimal("1") - Decimal(str(p))`.

`trainer/bsd_images.py` accepts PNG, JPEG, GIF, and WebP bytes, matching `data:image/<type>;base64,` URIs, or local paths inside `allowed_image_dirs` when opted in. Every image passes magic-byte detection, header pixel-dimension parsing (`width * height <= max_pixels`, rejecting malformed RIFF headers like `RIFF\x00\x00\x00\x00WEBP`), and MIME matching (`jpg` maps to `jpeg`). Valid inputs are re-encoded into a canonical lowercase `data:image/<mime>;base64,...` URI so trailing padding bits match.

Local paths walk each component below the resolved root with `O_DIRECTORY | O_NOFOLLOW`, open the leaf with `O_RDONLY | O_NOFOLLOW | O_NONBLOCK`, require a regular file with `0 < st_size <= max_image_bytes`, and read at most `max_image_bytes + 1` bytes. Non-`bytes` or non-`str` items raise `TypeError`. Blank strings, control characters, `://` URI schemes, `..` traversal segments, symlinks, non-regular files, and outside paths raise `ValueError`.

Test doubles and minimal image generators live in `tests/bsd_mock.py` so mocks stay out of production code. Run the CPU test suite with the command below.

```bash
python -m pytest -q tests/test_bsd_grader.py
```
