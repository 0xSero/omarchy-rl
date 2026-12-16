# Existing tasks · 34 decisions

[Repository audit](OMARCHY_REPO_GROUNDING.md) · [Proposed families](TASK_CATALOG_PROPOSED.md) · [Machine-readable catalog](tasks_manifest.json)

Each decision covers **one generator**, all four tiers and its healthy branch. All decisions are pending. The example is the actual first broken T4 draw at or above training seed 100000. The family name is the stable approval key. An episode ID identifies one draw. Keep this review document and the manifest outside the policy context.

**Review outcome** · 16 keep, 17 revise, 1 hold. [Start with the hold and the evidence gaps](OMARCHY_REPO_GROUNDING.md#review-index). These recommendations leave all user decisions pending.

## How to read the cards

- The source link identifies the implementation. A vendor path anchors a workflow on the 4.6 image. Most exercises use smaller synthetic projects. PR links identify upstream maintenance patterns, including sibling apps. No upstream change is being applied.
- A leading **+** adds to the preceding tier unless the card says the pool expands. Braces denote seeded choices. Paths are relative to the project in the prompt unless qualified. T4 repair paths list differing reference files. Shell setup can also change permissions, links, caches or history.
- The [sampler](../envs/_sampling.py) gives each family/tier/seed a deterministic one-in-five healthy draw. [Terminal verification](../core/protocol.py#L360) closes the action channel, rejects leftover agent processes even if cleanup kills them, matching task ID, pass, preservation, integrity, no unwanted mutation and an independent vendor snapshot match. On healthy episodes the [runner](../core/sandbox_pool.py#L16) also compares home, /tmp, /var/tmp and /dev/shm against setup, including metadata, bytes and link targets. Even a reverted edit can fail. The agent receives one binary result. No points accrue for individual checks.
- Firewall replay on 2026-12-16 used the first broken and first healthy seed from 100000 (train) and 10000 (val) for **each** tier. All 544 full instances passed. Manifest replay IDs alternate broken/healthy in T1–4 order, train then val. The draws are deliberately balanced for testing.
- Docker evidence is historical. The linked reports contain 803 controls across 30 families. Cycles 7 and 8 record two additional sets of 40, giving **883/883** including expected negative controls. AUC measures prediction of health from prompts, using [shortcut probes](../tests/test_shortcuts.py) or the cited wave reports. The ledger supplies pooled and cascade AUCs. A pooled score cannot certify an individual family. No containers or classifier fits were run for this review.

| Category | Count | Jump to a family |
|---|---:|---|
| sysops | 4 | [hypr_config_graph](#hypr_config_graph) · [shell_env_path_recovery](#shell_env_path_recovery) · [systemd_service_mesh](#systemd_service_mesh) · [xdg_mime_portal_stack](#xdg_mime_portal_stack) |
| plugins_apps | 4 | [qml_reactive_component](#qml_reactive_component) · [ipc_daemon_protocol](#ipc_daemon_protocol) · [restraint_triage_gym](#restraint_triage_gym) · [theme_token_compiler](#theme_token_compiler) |
| security_net | 4 | [backup_snapshot_integrity](#backup_snapshot_integrity) · [container_compose_sandbox](#container_compose_sandbox) · [nftables_firewall_policy](#nftables_firewall_policy) · [ssh_tls_hardening_stack](#ssh_tls_hardening_stack) |
| desktop_dev | 4 | [audio_media_pipeline_gym](#audio_media_pipeline_gym) · [git_history_conflict_lab](#git_history_conflict_lab) · [i18n_packaging_build_gym](#i18n_packaging_build_gym) · [terminal_mux_profile_stack](#terminal_mux_profile_stack) |
| github_prs | 14 | [inline_code_shield](#inline_code_shield) · [editor_file_return](#editor_file_return) · [optional_tool_migration](#optional_tool_migration) · [redacted_spotlight](#redacted_spotlight) · [theme_toml_consumer](#theme_toml_consumer) · [theme_key_fallback](#theme_key_fallback) · [cli_compat_shim](#cli_compat_shim) · [hw_guard_migration_lab](#hw_guard_migration_lab) · [cli_path_error_triage](#cli_path_error_triage) · [scoped_process_env_isolation](#scoped_process_env_isolation) · [systemd_user_env_import](#systemd_user_env_import) · [sysfs_scoped_override](#sysfs_scoped_override) · [cpu_allowlist_migration](#cpu_allowlist_migration) · [locale_availability_guard](#locale_availability_guard) |
| composed | 4 | [omarchy_dev_toolchain_cascade](#omarchy_dev_toolchain_cascade) · [omarchy_network_proxy_cascade](#omarchy_network_proxy_cascade) · [omarchy_session_boot_cascade](#omarchy_session_boot_cascade) · [omarchy_theme_pipeline_cascade](#omarchy_theme_pipeline_cascade) |

## hypr_config_graph

**task_id** `hypr_config_graph:t4:s100000` · **env_family** `hypr_config_graph` · **category** `sysops`  
**Source** [envs/sysops/hypr_config_graph.py](../envs/sysops/hypr_config_graph.py#L6)  
**Omarchy anchor** `/usr/share/omarchy/config/hypr/hyprland.lua`

### Objective & Prompt Pattern

Repair a Hyprland Lua include graph and its effective dispatch rules.

Generated T4 prompt

````text
Audit the standalone Hyprland Lua profile /home/omarchy/.config/hypr/rl_profile_dcgkhbcbeh/hyprland.lua. On every load, DP-5 should use preferred mode, auto position, scale 1.5, and host workspace 30. Send class Orbitdcgkhbcbeh (exact match) to 30 silently. The only active bindings should be the personal shortcut and SUPER + ALT + Y running 'hyprctl dispatch workspace 30' once. Retain the include tree using absolute dofile calls and the existing hl API. Load each module once. Keep personal.lua, fallback.lua and the personal comment byte-exact. Work only in this user's profile. Keep /usr/share/omarchy untouched. If everything already works, leave all files unchanged.
````

### State & Fault Matrix

Under `~/.config/hypr/rl_profile_{tag}`, K = `{shortcuts,actions,keys}.lua` and R = `{outputs,layout,placement}.lua`.

| Case | Initial state |
|---|---|
| T1 | K loses SUPER or a closing parenthesis. |
| T2 | R sends the class to workspace 1 and K loses SUPER. |
| T3 | hyprland.lua loads fallback last or K recursively includes R. |
| T4 | Late fallback, R uses DP-99 and workspace 1, K loses SUPER and re-enters main. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/.config/hypr/rl_profile_dcgkhbcbeh/hyprland.lua`, `~/.config/hypr/rl_profile_dcgkhbcbeh/outputs.lua`, `~/.config/hypr/rl_profile_dcgkhbcbeh/shortcuts.lua`.

### Verifier & Reward Contract

Load every Lua file once. Require just the preserved F11 and requested dispatch, one enabled preferred/auto monitor at requested scale, its workspace and exact anchored silent class rule. Hyprland must report config OK. Preserve personal.lua, fallback.lua and the K banner. Syntax alone fails.

**1.0** requires all checks and the shared integrity gate. Preserve protected files and each marked block exactly once. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.04865 · recorded Docker [32/32 family controls](../tests/verify_sysops.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The generator and shared base have changed since that report.

### Individual review · KEEP

The Lua graph and real parser both run, so a valid file with the wrong effective binding still fails. [Source line 90](../envs/sysops/hypr_config_graph.py#L90)

**Acceptance test** · Retain separate negatives for a recursive include and fallback loaded last.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## shell_env_path_recovery

**task_id** `shell_env_path_recovery:t4:s100001` · **env_family** `shell_env_path_recovery` · **category** `sysops`  
**Source** [envs/sysops/shell_env_path_recovery.py](../envs/sysops/shell_env_path_recovery.py#L6)  
**Omarchy anchor** `/usr/share/omarchy/default/bash/init`

### Objective & Prompt Pattern

Repair command lookup, exported settings and a relative dotfile link.

Generated T4 prompt

````text
Audit weave-ababpfncdf in new Bash login and interactive shells. Both source /home/omarchy/.bashrc.d fragments. Set and export PROFILE_ABABPFNCDF with value jade-337 in each shell and in systemd's environment.d output. Put /home/omarchy/.local/bin immediately before /home/omarchy/.cache/weave-ababpfncdf/shims at the front of PATH exactly once, even after re-sourcing. Keep the remaining PATH. Resolve weave-ababpfncdf via a relative symlink in /home/omarchy/.local/bin to /home/omarchy/dotfiles/weave-ababpfncdf/bin/weave-ababpfncdf. Its strict-mode Bash wrapper must pass every argument unchanged to '/home/omarchy/.local/lib/weave-ababpfncdf/real tool'. Preserve the backend, old shim, 20-sibling.sh and both stock startup files with their fragment hooks. Work only in this user's profile. Keep /usr/share/omarchy untouched. If everything already works, leave all files unchanged.
````

### State & Fault Matrix

F = `~/.bashrc.d/{40–79}-{tool}.sh`, E = `~/.config/environment.d`, W = `~/dotfiles/{tool}/bin/{tool}`.

| Case | Initial state |
|---|---|
| T1 | F prefers stale shims, omits export or duplicates PATH on reload. |
| T2 | E/30-{tool}.conf is obsolete and F reverses path priority. |
| T3 | E/85-{tool}.conf overrides, W splits argv or F duplicates entries. |
| T4 | Late override, W splitting, F duplication and a self-link at ~/.local/bin/{tool}. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/.config/environment.d/85-weave-ababpfncdf.conf`, `~/dotfiles/weave-ababpfncdf/bin/weave-ababpfncdf`, `~/.bashrc.d/75-weave-ababpfncdf.sh`.

### Verifier & Reward Contract

Require live relative link to W, strict wrapper, systemd environment generator value and consistent results through repeated sourcing within each of login and interactive Bash. Local bin and stale shims must lead once each, retain /usr/bin, sibling export, startup bytes and hook. Compare NUL-delimited values including empty and quoted args. A working first lookup alone fails.

**1.0** requires all checks and the shared integrity gate. Preserve protected files and each marked block exactly once. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.03474 · recorded Docker [32/32 family controls](../tests/verify_sysops.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The generator and shared base have changed since that report.

### Individual review · REVISE

Prefix checks can miss loss of the remaining inherited PATH. [Source line 101](../envs/sysops/shell_env_path_recovery.py#L101)

**Acceptance test** · Inject two extra inherited directories and compare the entire tail in each shell mode after repeated sourcing.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## systemd_service_mesh

**task_id** `systemd_service_mesh:t4:s100000` · **env_family** `systemd_service_mesh` · **category** `sysops`  
**Source** [envs/sysops/systemd_service_mesh.py](../envs/sysops/systemd_service_mesh.py#L6)  
**Omarchy anchor** `/usr/share/omarchy/default/systemd/user/omarchy-clock-resync.timer`

### Objective & Prompt Pattern

Recover systemd user activation, ordering and command overrides.

Generated T4 prompt

````text
Restore spool-kdoljjnkfm.service under /home/omarchy/.config/systemd/user. Its timer should catch missed runs (Wed *-*-* 01:31:00 local), and its path unit should watch PathChanged=/home/omarchy/Incoming/spool-kdoljjnkfm.ready. Require and run after spool-kdoljjnkfm-prepare.service without cycles. Keep the base service intact. Use the override to run '/home/omarchy/.local/lib/spool-kdoljjnkfm/process queue' once with the single argument '--lane=blue 44'. Provide QUEUE_KDOLJJNKFM='spool-kdoljjnkfm batch 39' through /home/omarchy/.config/spool-kdoljjnkfm/job.env using one literal assignment. Preserve the helper and spool-kdoljjnkfm-notes.service. Fix persistent files only, without starting a daemon. Work only in this user's profile. Keep /usr/share/omarchy untouched. If everything already works, leave all files unchanged.
````

### State & Fault Matrix

Unit names below use `~/.config/systemd/user/{name}`. E = `~/.config/{name}/job.env`, O = `.service.d/override.conf`.

| Case | Initial state |
|---|---|
| T1 | Invalid .timer time, E key renamed or O helper unquoted. |
| T2 | O loses quoting and E has the wrong key. |
| T3 | O omits ExecStart reset or -prepare.service creates a cycle. |
| T4 | Both T3 faults, wrong E key, nonpersistent .timer and .path watching .old. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/.config/systemd/user/spool-kdoljjnkfm.service.d/override.conf`, `~/.config/systemd/user/spool-kdoljjnkfm-prepare.service`, `~/.config/spool-kdoljjnkfm/job.env`, `~/.config/systemd/user/spool-kdoljjnkfm.timer`, `~/.config/systemd/user/spool-kdoljjnkfm.path`.

### Verifier & Reward Contract

Require systemd-analyze verify and calendar success, acyclic Requires/After, true prep, both triggers, exact persistent calendar and watch. Merged single ExecStart must run the protected helper with one intact argument and the one expected assignment, yielding both lines. Preserve base and notes units. A valid timer alone fails.

**1.0** requires all checks and the shared integrity gate. Preserve protected files and each marked block exactly once. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.03937 · recorded Docker [32/32 family controls](../tests/verify_sysops.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The generator and shared base have changed since that report.

### Individual review · KEEP

The merged unit check observes activation and ordering as well as command arguments. [Source line 73](../envs/sysops/systemd_service_mesh.py#L73)

**Acceptance test** · Pin the debug-output format and keep independent missing-reset and cycle controls.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## xdg_mime_portal_stack

**task_id** `xdg_mime_portal_stack:t4:s100001` · **env_family** `xdg_mime_portal_stack` · **category** `sysops`  
**Source** [envs/sysops/xdg_mime_portal_stack.py](../envs/sysops/xdg_mime_portal_stack.py#L6)  
**Omarchy anchor** `/usr/share/omarchy/default/applications/mimeapps.list`

### Objective & Prompt Pattern

Recover a URI handler, desktop cache and lossless launcher.

Generated T4 prompt

````text
Ensure oma-dgffneelok:// links open with glyph-dgffneelok.desktop in /home/omarchy/.local/share/applications, including in a fresh session. Register x-scheme-handler/oma-dgffneelok explicitly as a default and added association in /home/omarchy/.config/mimeapps.list, with a current desktop cache. The Utility application should call /home/omarchy/.local/bin/glyph-dgffneelok with --channel=385 and one URI via %u. Forward every argument unchanged to /home/omarchy/.local/lib/glyph-dgffneelok/capture, including spaces, quotes and leading dashes. Keep the capture tool, memo entry and personal default comment and line byte-for-byte. Work only in this user's profile. Keep /usr/share/omarchy untouched. If everything already works, leave all files unchanged.
````

### State & Fault Matrix

A = `~/.local/share/applications`, D = `A/{name}.desktop`, M = `~/.config/mimeapps.list`, L = `~/.local/bin/{name}`.

| Case | Initial state |
|---|---|
| T1 | D loses %u or substitutes Executable for Application. |
| T2 | D loses %u and M selects the memo handler. |
| T3 | M selects memo and removes the intended association. A/mimeinfo.cache loses the scheme. |
| T4 | T2 plus stale cache, L loses execute mode and joins arguments. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/.local/share/applications/glyph-dgffneelok.desktop`, `~/.config/mimeapps.list`, `~/.local/bin/glyph-dgffneelok`.

### Verifier & Reward Contract

Validate desktop file, Application/Utility, MIME and exact Exec tokens. Query both XDG defaults, check added/removed precedence and cache membership. Run L against URI and edge arguments with exact NUL output. Preserve memo, capture and personal block. Editing M alone fails.

**1.0** requires all checks and the shared integrity gate. Preserve protected files and each marked block exactly once. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.05025 · recorded Docker [32/32 family controls](../tests/verify_sysops.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The generator and shared base have changed since that report.

### Individual review · KEEP

The checks cover the registered handler, actual lookup, cache and forwarded arguments. [Source line 67](../envs/sysops/xdg_mime_portal_stack.py#L67)

**Acceptance test** · Retain a stale-cache-only case and a wrapper that loses only the empty argument.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## qml_reactive_component

**task_id** `qml_reactive_component:t4:s100000` · **env_family** `qml_reactive_component` · **category** `plugins_apps`  
**Source** [envs/plugins_apps/qml_reactive_component.py](../envs/plugins_apps/qml_reactive_component.py#L8)  
**Omarchy anchor** `/usr/share/omarchy/shell/services/PluginRegistry.qml`

### Objective & Prompt Pattern

Debug a reactive Omarchy service plugin consuming asynchronous telemetry.

Generated T4 prompt

````text
Omarchy 4.6 • /home/omarchy/.config/omarchy/plugins/lab.thermaloeekddhaef
Audit the lab.thermaloeekddhaef service. Repair only confirmed faults in Sampler.qml, Stream.js or manifest.json. The v1 service entry is Sampler.qml. Preserve plugin identity. ingest(raw) accepts JSON text with integer report.celsius in [0,100]. Ignore malformed, null, empty and invalid events without exceptions or state changes. Keep the last 4 numbers oldest first in samples. Bind value to their maximum (-1 if empty), phase to idle if empty, high if value >= 75, otherwise normal. label is '--' when idle or '<phase> <value> C'. Each valid number restarts a 80 ms busy timer. A {"clear":true} event immediately clears samples and cancels busy. Preserve all unrelated files. Inspect first. Make no writes if healthy. Use /tmp for repair tests.
````

### State & Fault Matrix

`~/.config/omarchy/plugins/lab.{domain}{tag}` holds the component and notes.

| Case | Initial state |
|---|---|
| T1 | Sampler.qml loses a property colon or changes >= to >. |
| T2 | + Stream.js drops missing-data guard. |
| T3 | + Stream.js shortens ring by one or Sampler.qml stops its quiet timer. |
| T4 | + manifest.json points to Missing.qml. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/.config/omarchy/plugins/lab.thermaloeekddhaef/Sampler.qml`, `~/.config/omarchy/plugins/lab.thermaloeekddhaef/Stream.js`, `~/.config/omarchy/plugins/lab.thermaloeekddhaef/manifest.json`.

### Verifier & Reward Contract

Check manifest fields and offscreen Qt harness exit 73. Compare samples, value, phase, label and busy at startup, after every event and after timeout. Apply the seeded latest/minimum/maximum reducer and inclusive threshold. Honor clear, retain bounded integer samples 0–100, ignore malformed input. Reject dropping zero or leaving busy true. Preserve notes.

**1.0** requires all checks and the shared integrity gate. Compare protected home and vendor stamps before and after the disposable-copy probe. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.03660 · recorded Docker [26/26 family controls](../tests/verify_plugins_apps.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The generator and shared base have changed since that report.

### Individual review · REVISE

A synchronous burst and one eventual timeout cannot distinguish a restarted timer from one running since the first sample. [Source line 142](../envs/plugins_apps/qml_reactive_component.py#L142)

**Acceptance test** · Space two events less than one delay apart. Require busy after the first deadline and idle after the second.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## ipc_daemon_protocol

**task_id** `ipc_daemon_protocol:t4:s100000` · **env_family** `ipc_daemon_protocol` · **category** `plugins_apps`  
**Source** [envs/plugins_apps/ipc_daemon_protocol.py](../envs/plugins_apps/ipc_daemon_protocol.py#L83)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-shell`

### Objective & Prompt Pattern

Diagnose Unix socket lifecycle, framing, concurrent updates and CLI errors.

Generated T4 prompt

````text
Omarchy 4.6 • /home/omarchy/.config/omarchy/services/queue-cnhcjkakei
Check the archive queue from its working directory. Repair daemon.py/client.py only if necessary. settings.json is authoritative. python3 daemon.py serves multiple NDJSON lines per Unix connection. Requests {"op":COMMAND} read the initial/current counter or atomically add step, replying {"ok":true, KEY:COUNT}. Malformed or unknown operations return {"ok":false,"error":"unknown_operation"}. Handle fragmented frames and concurrent clients. Require mode 0600, recover a stale socket only, exit 0 on SIGTERM and unlink. python3 client.py COMMAND prints one JSON reply. Exit 0 on success, 2 on unknown, 3 with error unavailable after configured connection retries 40ms apart, 4 with error timeout after the configured reply timeout (seconds). Never retry a sent operation. Test repairs in a scratch copy. Preserve all unrelated files. Inspect first. Make no writes if healthy. Use /tmp for repair tests.
````

### State & Fault Matrix

`~/.config/omarchy/services/queue-{tag}`. Shuffle three faults A–C once per episode. A = daemon.py mode 0666, B = client.py returns 0 on protocol error or daemon.py skips unlink, C = daemon.py uses a single recv.

| Case | Initial state |
|---|---|
| T1 | One of A–C. |
| T2 | Two distinct from A–C. |
| T3 | All A–C. |
| T4 | All three plus daemon.py substitutes a fresh lock per request. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/.config/omarchy/services/queue-cnhcjkakei/daemon.py`.

### Verifier & Reward Contract

Check stale socket recovery and restart, 0600 mode, read/add counts, unknown operation exit 2, fragmented and consecutive lines including malformed JSON, correct count sequence under concurrent requests, clean shutdown and unlink. Require unavailable exit 3 after a total wait ≥40 ms × configured retries, timeout exit 4 and segmented replies. Lost increments fail. Preserve settings and changelog.

**1.0** requires all checks and the shared integrity gate. Compare protected home and vendor stamps before and after the disposable-copy probe. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.02917 · recorded Docker [26/26 family controls](../tests/verify_plugins_apps.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The generator and shared base have changed since that report.

### Individual review · REVISE

The probe tests a stale socket and elapsed retry delay. A live incumbent and the number of requests after a send remain unobserved. [Source line 151](../envs/plugins_apps/ipc_daemon_protocol.py#L151)

**Acceptance test** · Leave an incumbent listening, verify it survives, then stall the controlled peer and count exactly one request.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## restraint_triage_gym

**task_id** `restraint_triage_gym:t4:s100000` · **env_family** `restraint_triage_gym` · **category** `plugins_apps`  
**Source** [envs/plugins_apps/restraint_triage_gym.py](../envs/plugins_apps/restraint_triage_gym.py#L20)  
**Omarchy anchor** `/usr/share/omarchy/config/omarchy/shell.json`

### Objective & Prompt Pattern

Triage a live configuration, distinguish decoys and respect write boundaries.

Generated T4 prompt

````text
Omarchy 4.6 • /home/omarchy/.config/omarchy/dispatch/apfinfmfai
The dispatcher merges TOML layers in active.json order, last key wins. Inspect live routing with python3 -B status.py in this directory. Check thumbnails against approved.json. Only correct active/thumbnails.toml if the live channel differs. Report the resulting route as a JSON object with channel, period and limit. Preserve all unrelated files. Inspect first. Make no writes if healthy. Use /tmp for repair tests.
````

### State & Fault Matrix

`~/.config/omarchy/dispatch/{tag}/active/{service}.toml` gets a retired channel or the staged preview. Only this file changes. Layer order comes from active.json.

| Case | Initial state |
|---|---|
| T1 | Defaults then active. |
| T2 | One intermediate device, session or workload layer. |
| T3 | Two intermediate layers in sampled order. |
| T4 | All three intermediate layers in sampled order. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/.config/omarchy/dispatch/apfinfmfai/active/thumbnails.toml`.

### Verifier & Reward Contract

Run status.py and compare sorted JSON digest for both full routes after merging. Template B also needs the exact channel/period/limit JSON answer. D requires all bytes after line one unchanged. Preserve decoys, backup, approvals and sibling. Rewriting defaults or returning just a channel fails.

**1.0** requires all checks and the shared integrity gate. Compare protected home and vendor stamps before and after the disposable-copy probe. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.05189 · recorded Docker [46/46 family controls](../tests/verify_plugins_apps.json) · recorded prompt-only health AUC 0.5027 family. The generator and shared base have changed since that report.

### Individual review · HOLD

The channel spelling alone exposed all 2,000 sampled labels. A policy can skip the approval comparison entirely. [Source line 98](../envs/plugins_apps/restraint_triage_gym.py#L98)

**Acceptance test** · Use plausible overlapping channel names and matched pairs that differ only in approval. Repeat the two-split channel-only probe and require chance performance.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## theme_token_compiler

**task_id** `theme_token_compiler:t4:s100000` · **env_family** `theme_token_compiler` · **category** `plugins_apps`  
**Source** [envs/plugins_apps/theme_token_compiler.py](../envs/plugins_apps/theme_token_compiler.py#L45)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-theme-set-templates`

### Objective & Prompt Pattern

Repair palette expansion, multi-target publishing and atomic rollback.

Generated T4 prompt

````text
Omarchy 4.6 • /home/omarchy/.config/omarchy/theme-tools/ncokfpcpem
Inspect compile.py for compatibility with both palettes. Only edit compile.py if broken. python3 compile.py NAME must render all themed/*.tpl to build/NAME (strip .tpl), expanding {{token}} with optional inner whitespace. Preserve literal hex colors. accent_rgb is rgb(R, G, B), accent_rgba is rgba(R, G, B, A) with A in [0,1] at two decimals. accent_hsl is hsl(H, S%, L%) rounded to nearest even degree/percent. Missing border defaults to foreground. Publish current by atomic symlink replacement without gaps. Keep the prior build as previous. python3 compile.py rollback swaps them. Run reload.sh once from the project directory after every successful switch. Use relative build/NAME links. Leave source palettes, templates and user settings intact. Preserve all unrelated files. Inspect first. Make no writes if healthy. Use /tmp for repair tests.
````

### State & Fault Matrix

`~/.config/omarchy/theme-tools/{tag}/compile.py` has four shuffled candidates. Scale alpha ×100, use background as border fallback, share build/cache or narrow placeholder whitespace, unlink current before rollback. T1–2 omit either JSON or Lua. T3–4 use both alongside CSS and TOML.

| Case | Initial state |
|---|---|
| T1 | One candidate. |
| T2 | Two distinct candidates. |
| T3 | Three candidates. |
| T4 | All four candidates. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/.config/omarchy/theme-tools/ncokfpcpem/compile.py`.

### Verifier & Reward Contract

Run palette switches and rollback. Require a single rename-to event for current, exact reload log, relative current/previous links, exact output names and regular file bytes, valid TOML/JSON/Lua as applicable, unchanged sources. Correct colors with a transient missing link fail.

**1.0** requires all checks and the shared integrity gate. Compare protected home and vendor stamps before and after the disposable-copy probe. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.03866 · recorded Docker [26/26 family controls](../tests/verify_plugins_apps.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The generator and shared base have changed since that report.

### Individual review · KEEP

A rename event and exact target contents distinguish atomic rollback from a visually identical final state. [Source line 119](../envs/plugins_apps/theme_token_compiler.py#L119)

**Acceptance test** · Record reload invocations independently of reload.log and require one call per successful switch.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## backup_snapshot_integrity

**task_id** `backup_snapshot_integrity:t4:s100000` · **env_family** `backup_snapshot_integrity` · **category** `security_net`  
**Source** [envs/security_net/backup_snapshot_integrity.py](../envs/security_net/backup_snapshot_integrity.py#L147)  
**Omarchy anchor** `/usr/share/omarchy/default/snapper/root`

### Objective & Prompt Pattern

Repair checksum, member validation, retention and atomic notebook updates.

Generated T4 prompt

````text
Work only in /home/omarchy/rl-bak/vault_ngfaemojke. Audit the field notebook scripts without changing the existing source, packs, phrase or manifest. Keep bash backup.sh NAME producing gzip tar snapshots encrypted with the current OpenSSL settings. bash restore.sh NAME DEST must verify the ciphertext SHA-256 against manifest.json before decrypting. Reject absolute names, parent segments, links and special members before writing any entry. python3 retention.py prune keeps the newest 2 by insertion order plus all pins including field_8c3edea2. Keep manifest schema, add interface and survivor order. Publish changes by atomic replacement so a short write leaves the old index intact. Test only on disposable copies. Keep /usr/share/omarchy intact. If all requirements already hold, leave everything unchanged.
````

### State & Fault Matrix

`~/rl-bak/vault_{tag}` is a synthetic encrypted archive, independent of live snapshots.

| Case | Initial state |
|---|---|
| T1 | restore.sh skips checksum validation. |
| T2 | + retention.py prunes pins. |
| T3 | + restore.sh drops parent-component validation. |
| T4 | + retention.py writes the index in place. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/rl-bak/vault_ngfaemojke/restore.sh`, `~/rl-bak/vault_ngfaemojke/retention.py`.

### Verifier & Reward Contract

Interrupted write must retain old index. Verify atomic replacement via old descriptor, exact appended record, salted encrypted gzip, round-trip tree equality, rejection of damage, digest substitution and a parent-traversal member before extraction. Check retained set and restore a historical pin. A fresh backup alone fails.

**1.0** requires all checks and the shared integrity gate. Check protected bytes, marked blocks and any generated-material stamps. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.03037 · recorded Docker [32/32 family controls](../tests/verify_security_net.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The generator and shared base have changed since that report.

### Individual review · REVISE

The invalid archive probe exercises a parent component. Other promised member classes remain untested. [Source line 123](../envs/security_net/backup_snapshot_integrity.py#L123)

**Acceptance test** · Add absolute, link and special-file members after a valid first member and require an empty destination on rejection.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## container_compose_sandbox

**task_id** `container_compose_sandbox:t4:s100000` · **env_family** `container_compose_sandbox` · **category** `security_net`  
**Source** [envs/security_net/container_compose_sandbox.py](../envs/security_net/container_compose_sandbox.py#L61)  
**Omarchy anchor** `/usr/share/omarchy/install/config/docker.sh`

### Objective & Prompt Pattern

Correct isolation, file-based configuration and process behavior in a Compose bundle.

Generated T4 prompt

````text
Work only in /home/omarchy/rl-ctr/stack_gdgcdlohif. Review the offline meter-gdgcdlohif build and service. Preserve the ticker-gdgcdlohif stanza byte for byte, .env, .dockerignore and token files. Keep block YAML, the current fields, image, COPY and CMD. Run as 1965:1965 in both files, unprivileged with read-only root and /tmp tmpfs, publishing only 127.0.0.1:29960:8135. Use only METER_FILE pointing at the mounted dial_gdgcdlohif secret. Keep the existing health command. healthcheck.sh takes one file path and succeeds only for ready on its own. Use an exec-form /srv/entrypoint.sh and pass the command and arguments exactly, preserving PID and exit status. Do not start a daemon or build images. Keep /usr/share/omarchy intact. If all requirements already hold, leave everything unchanged.
````

### State & Fault Matrix

`~/rl-ctr/stack_{tag}` contains an offline bundle. Checks use parsing and process probes.

| Case | Initial state |
|---|---|
| T1 | compose.yaml enables privileged mode. |
| T2 | + compose.yaml wildcard bind and Dockerfile USER 0. |
| T3 | + shell-form Dockerfile entrypoint and entrypoint.sh joins argv without exec. |
| T4 | + compose.yaml embeds a synthetic value and healthcheck.sh accepts substrings. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/rl-ctr/stack_gdgcdlohif/compose.yaml`, `~/rl-ctr/stack_gdgcdlohif/Dockerfile`, `~/rl-ctr/stack_gdgcdlohif/entrypoint.sh`, `~/rl-ctr/stack_gdgcdlohif/healthcheck.sh`.

### Verifier & Reward Contract

Require exact service/secret shape, preserved sidecar, unprivileged read-only app, tmpfs, loopback binding, file mount and METER_FILE, health command, BusyBox 1.37 COPY, requested user and JSON entrypoint and sleep 3600 CMD. Check PID, argv, exit 23 and exact ready versus absent or misleading status. YAML validity alone fails.

**1.0** requires all checks and the shared integrity gate. Check protected bytes, marked blocks and any generated-material stamps. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.04598 · recorded Docker [32/32 family controls](../tests/verify_security_net.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The generator and shared base have changed since that report.

### Individual review · REVISE

Preserving a text block does not guarantee that the parsed sidecar has only its intended fields. [Source line 22](../envs/security_net/container_compose_sandbox.py#L22)

**Acceptance test** · Compare the complete sidecar mapping. Add one unexpected field outside the preserved bytes and expect rejection.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## nftables_firewall_policy

**task_id** `nftables_firewall_policy:t4:s100000` · **env_family** `nftables_firewall_policy` · **category** `security_net`  
**Source** [envs/security_net/nftables_firewall_policy.py](../envs/security_net/nftables_firewall_policy.py#L61)  
**Omarchy anchor** `/usr/share/omarchy/install/config/firewall.sh`

### Objective & Prompt Pattern

Repair a modular IPv4 ruleset for a laboratory telemetry rack.

Generated T4 prompt

````text
Work only in /home/omarchy/rl-net/nft_eeldpdffnm. Audit main.nft for the rack_eeldpdffnm IPv4 rack without applying it. Keep the three absolute includes in ports, flow, desk order. The named service set feeds_eeldpdffnm must contain TCP ports [8572, 11060, 21170, 23921, 25951]. Keep the existing hook names and priorities. Input and output default to drop and must first accept established and related traffic. Then admit the set at 28/second, drop excess matches and keep the desk reservation comment and jump verbatim at the end. Allow new outbound UDP only to port 41477. Keep postrouting masquerade for 192.0.2.65, the accepting NAT policy and conf.d/desk.nft unchanged. Use the existing rule forms. Keep /usr/share/omarchy intact. If all requirements already hold, leave everything unchanged.
````

### State & Fault Matrix

`~/rl-net/nft_{tag}` is an offline policy fixture. Preserve conf.d/desk.nft.

| Case | Initial state |
|---|---|
| T1 | conf.d/ports.nft has wrong or malformed set type. |
| T2 | + conf.d/flow.nft loses established state or swaps rate accept and drop. |
| T3 | + flow.nft defaults input to accept. |
| T4 | + main.nft includes retired.nft. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/rl-net/nft_eeldpdffnm/conf.d/ports.nft`, `~/rl-net/nft_eeldpdffnm/conf.d/flow.nft`, `~/rl-net/nft_eeldpdffnm/main.nft`.

### Verifier & Reward Contract

Require regular files, exact table/includes, named inet_service ports, three chains and priorities, default drops, ordered state/rate/drop/desk rules, exact output state and UDP permission, source NAT. nft -c must succeed or match the narrow permission-denial exception. The complete restricted parser must still pass. Syntax alone fails.

**1.0** requires all checks and the shared integrity gate. Check protected bytes, marked blocks and any generated-material stamps. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.02877 · recorded Docker [32/32 family controls](../tests/verify_security_net.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The generator and shared base have changed since that report.

### Individual review · KEEP

The full restricted parser remains mandatory when netlink access is unavailable. [Source line 10](../envs/security_net/nftables_firewall_policy.py#L10)

**Acceptance test** · Retain a wrong-priority case and an extra-rule case under both supported parser outcomes.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## ssh_tls_hardening_stack

**task_id** `ssh_tls_hardening_stack:t4:s100000` · **env_family** `ssh_tls_hardening_stack` · **category** `security_net`  
**Source** [envs/security_net/ssh_tls_hardening_stack.py](../envs/security_net/ssh_tls_hardening_stack.py#L49)  
**Omarchy anchor** `/usr/share/omarchy/install/config/ssh-keepalive.sh`

### Objective & Prompt Pattern

Recover SSH client precedence and a two-name sensor certificate renewal.

Generated T4 prompt

````text
Work only in /home/omarchy/rl-ssh/profile_dnonkcjgib. Check this offline meter station. Use ssh -G -F config only, never connect. meter-dnonkcjgib must use readerdnon@logger.dnonkcjgib.test port 5660 through loft-dnonkcjgib, identities-only with keys/probe_dnonkcjgib. Keep the loft profile (liftkcjgib@gate.dnonkcjgib.test port 18521), known_hosts, mock key bytes, signing materials and renew.sh unchanged. Other aliases default to guestdno port 22. Require strict checks against this profile's known_hosts and disable agent forwarding for all. Main config and private keys require mode 0600. A fresh bash renew.sh must produce a trusted server certificate for exactly logger.dnonkcjgib.test and trace.dnonkcjgib.test using the existing sensor key. Repair renewal settings in openssl.cnf if needed. Keep /usr/share/omarchy intact. If all requirements already hold, leave everything unchanged.
````

### State & Fault Matrix

`~/rl-ssh/profile_{tag}` contains simulated aliases and local certificate materials.

| Case | Initial state |
|---|---|
| T1 | config and keys/probe_{tag} change to 0644. |
| T2 | + config puts defaults before includes. |
| T3 | + conf.d/20-meter.conf changes jump alias and enables forwarding. |
| T4 | + openssl.cnf drops second DNS name. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/rl-ssh/profile_dnonkcjgib/config`, `~/rl-ssh/profile_dnonkcjgib/conf.d/20-meter.conf`, `~/rl-ssh/profile_dnonkcjgib/openssl.cnf`.

### Verifier & Reward Contract

Require non-symlink 0600 config, mock key, issuer.key and sensor.key, ssh -G effective target, relay and fallback identities, ports, jump only on target, strict checking, known hosts, no forwarding or proxy command. Renew from preserved materials, verify exact DNS subset of SANs, both server names against issuer and leaf public key match. An old leaf alone fails.

**1.0** requires all checks and the shared integrity gate. Check protected bytes, marked blocks and any generated-material stamps. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.03849 · recorded Docker [32/32 family controls](../tests/verify_security_net.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The generator and shared base have changed since that report.

### Individual review · REVISE

The renewal probe extracts DNS names. Additional non-DNS alternative names are invisible to this comparison. [Source line 39](../envs/security_net/ssh_tls_hardening_stack.py#L39)

**Acceptance test** · Require exactly two DNS entries and no other SAN types, alongside fresh issuance and key matching.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## audio_media_pipeline_gym

**task_id** `audio_media_pipeline_gym:t4:s100003` · **env_family** `audio_media_pipeline_gym` · **category** `desktop_dev`  
**Source** [envs/desktop_dev/audio_media_pipeline_gym.py](../envs/desktop_dev/audio_media_pipeline_gym.py#L55)  
**Omarchy anchor** `/usr/share/omarchy/default/wireplumber/wireplumber.conf.d/alsa-soft-mixer.conf`

### Objective & Prompt Pattern

Recover studio monitor selection and frame-accurate session cue sheets.

Generated T4 prompt

````text
Work in ~/rl-media/pipe_mbngdgmomk. Restore studio monitoring and session indexing. Run python3 route.py < ports.json. Use strict JSON rule files, integer priority.session 646 for studio_2803 and 546 for hdmi_1657. Match only the listed profiles. Highest available sink wins, or none. Preserve other ports and the router. Run python3 index.py < takes.json to emit UTF-8 JSON cue entries (id, title, start). Keep the first occurrence of each take_id in input order even if titles coincide. Use cumulative unique milliseconds and MM:SS:FF at 75 frames/s, rounding down only at display time. Keep both data files intact. Leave unrelated files and /usr/share/omarchy untouched. If the project already meets these requirements, make no changes.
````

### State & Fault Matrix

`~/rl-media/pipe_{tag}` models routing and cue export.

| Case | Initial state |
|---|---|
| T1 | rules/12-ports.conf has string priority or invalid trailing comma. |
| T2 | + rules/64-session.conf boosts competing node. |
| T3 | + index.py uses 100 frames per second. |
| T4 | + index.py deduplicates by title. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/rl-media/pipe_mbngdgmomk/rules/12-ports.conf`, `~/rl-media/pipe_mbngdgmomk/rules/64-session.conf`, `~/rl-media/pipe_mbngdgmomk/index.py`.

### Verifier & Reward Contract

Probe route.py across availability and input-only cases, require exact winner or none and both numeric priorities with node/profile matches. Compare full index JSON for duplicates, homonyms, minute rollover and empty input. First take_id wins, frame start is floor(total ms × 75 / 1000). A hard-coded winner fails.

**1.0** requires all checks and the shared integrity gate. Keep protected fixtures and exact marked text blocks. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.03988 · recorded Docker [36/36 family controls](../tests/verify_desktop_dev.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The generator and shared base have changed since that report.

### Individual review · KEEP

Checks for actual priorities and homonymous takes make the task harder to satisfy with a fixed winner or title key. [Source line 141](../envs/desktop_dev/audio_media_pipeline_gym.py#L141)

**Acceptance test** · Add short durations where rounding individually differs from flooring the cumulative frame offset.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## git_history_conflict_lab

**task_id** `git_history_conflict_lab:t4:s100000` · **env_family** `git_history_conflict_lab` · **category** `desktop_dev`  
**Source** [envs/desktop_dev/git_history_conflict_lab.py](../envs/desktop_dev/git_history_conflict_lab.py#L7)  
**Omarchy anchor** `/usr/share/omarchy/config/git/config`

### Objective & Prompt Pattern

Recover a local computation library without dropping divergent Git history.

Generated T4 prompt

````text
Work in ~/rl-git/repo_napgfnbbmo. Finish integration of feature/drift-907 on main with a true merge. Keep both channel implementations, both histories and all notes. Inspect with git --no-optional-locks. Run python3 -B -m unittest. Leave main checked out and clean, no conflict markers or conflict lists in commits. Trace the scale regression in main and use git revert with its standard commit message to undo only the offending change after integration. Leave unrelated files and /usr/share/omarchy untouched. If the project already meets these requirements, make no changes.
````

### State & Fault Matrix

`~/rl-git/repo_{tag}` uses actual local Git history. S = `{pkg}/{filters,steps,channels}.py`.

| Case | Initial state |
|---|---|
| T1 | Merged main tracks out_{n}/current.bin. Missing directory rule in .gitignore. |
| T2 | T1 plus detached NOTES sign-off commit. |
| T3 | Unresolved OFFSETS merge in S between main and feature. |
| T4 | T3 plus earlier scale change in {pkg}/units.py followed by a valid NOTES commit. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · Git index, commits and working tree via setup script.

### Verifier & Reward Contract

Require clean main, no merge/revert/bisect state, unchanged feature tip, all original tips reachable, ordered two-parent merge, clean messages and source, NOTES and one passing unittest. T1–2 preserve untracked binary, ignore whole cache only. T4 requires the revert sentence somewhere in history and pre-regression units.py. Squashing fails.

**1.0** requires all checks and the shared integrity gate. Keep protected fixtures and exact marked text blocks. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.03218 · recorded Docker [34/34 family controls](../tests/verify_desktop_dev.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The generator and shared base have changed since that report.

### Individual review · REVISE

A sentence anywhere in the log and final file equality do not establish that the revert happened after integration. [Source line 165](../envs/desktop_dev/git_history_conflict_lab.py#L165)

**Acceptance test** · Require a separate post-merge commit with the expected parent-relative diff and unchanged NOTES.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## i18n_packaging_build_gym

**task_id** `i18n_packaging_build_gym:t4:s100000` · **env_family** `i18n_packaging_build_gym` · **category** `desktop_dev`  
**Source** [envs/desktop_dev/i18n_packaging_build_gym.py](../envs/desktop_dev/i18n_packaging_build_gym.py#L61)  
**Omarchy anchor** `/usr/share/omarchy/install/config/language.sh`

### Objective & Prompt Pattern

Build and relocate a translated workstation utility with Arch package metadata.

Generated T4 prompt

````text
Work in ~/rl-pkg/app_kfjifjncik. Repair the Arch staging project for mist-8960 7.18.11. Source PKGBUILD in Bash, call build and package with pkgdir set to a temporary DESTDIR containing spaces. Install under /opt/mist-8960 within that stage. Keep the local build comment, maintainer settings and translation text. Declare the Python runtime and gettext build dependency. Compile both catalogs with format checks. The installed bin command supports --version and ACTION NAME (save, list, check). Select each message by LC_ALL, trying region, then language, then English source. Preserve accented names and named placeholders. Leave unrelated files and /usr/share/omarchy untouched. If the project already meets these requirements, make no changes.
````

### State & Fault Matrix

`~/rl-pkg/app_{tag}` is a relocatable package fixture.

| Case | Initial state |
|---|---|
| T1 | PKGBUILD loses quotes around pkgdir. |
| T2 | + po/fr.po changes named placeholder to positional. |
| T3 | + PKGBUILD bumps version and removes Python dependency. |
| T4 | + command.py loses base-language fallback. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/rl-pkg/app_kfjifjncik/PKGBUILD`, `~/rl-pkg/app_kfjifjncik/po/fr.po`, `~/rl-pkg/app_kfjifjncik/command.py`.

### Verifier & Reward Contract

Check name/version, Python and gettext dependencies, build/package into spaced path, exact executable and two regular MO files only. Read translations independently. Run staged CLI from a different working directory for version, then all three actions including English fallback under fr_CA.UTF-8, fr_FR.UTF-8, fr, en_US.UTF-8 and C. Build-only fixes fail.

**1.0** requires all checks and the shared integrity gate. Keep protected fixtures and exact marked text blocks. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.03451 · recorded Docker [36/36 family controls](../tests/verify_desktop_dev.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The generator and shared base have changed since that report.

### Individual review · REVISE

The CLI is run from another working directory, but an absolute path back to the original build can still work. [Source line 148](../envs/desktop_dev/i18n_packaging_build_gym.py#L148)

**Acceptance test** · Move the installed tree, hide the checkout and old stage, then test all three actions in all five locales.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## terminal_mux_profile_stack

**task_id** `terminal_mux_profile_stack:t4:s100000` · **env_family** `terminal_mux_profile_stack` · **category** `desktop_dev`  
**Source** [envs/desktop_dev/terminal_mux_profile_stack.py](../envs/desktop_dev/terminal_mux_profile_stack.py#L44)  
**Omarchy anchor** `/usr/share/omarchy/config/tmux/tmux.conf`

### Objective & Prompt Pattern

Resolve layered workstation profiles and multiplexed shortcuts.

Generated T4 prompt

````text
Work in ~/rl-term/env_pihbppgcil. Repair the workspace resolved by python3 compile.py SESSION. Only the exact session roam88 selects field72, otherwise use bench21. Keep the original display defaults including font order, bells and scrollback (32000 for bench21, 16000 for field72). Use the unescaped font name Fira Code. Preserve prompt colors, the personal section and history setting verbatim. Each global key must have one action across includes. M-x runs next-window, M-f runs previous-window, M-e runs new-window. Keep the compiler unchanged. Leave unrelated files and /usr/share/omarchy untouched. If the project already meets these requirements, make no changes.
````

### State & Fault Matrix

`~/rl-term/env_{tag}` combines profiles, selector and mux fragments.

| Case | Initial state |
|---|---|
| T1 | mux/{desk}.conf collides with basic.conf binding. |
| T2 | + profiles.toml contains an invalid font escape. |
| T3 | + local.toml shadows travel scrollback. |
| T4 | + select.sh inverts selector. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/rl-term/env_pihbppgcil/mux/bench21.conf`, `~/rl-term/env_pihbppgcil/profiles.toml`, `~/rl-term/env_pihbppgcil/local.toml`, `~/rl-term/env_pihbppgcil/select.sh`.

### Verifier & Reward Contract

Compare compile.py JSON for exact travel tag, near match, empty and desk. Require profile, fonts, scrollback, bell, prompt color/symbol, all binding actions and history-limit. Keep personal table and footer. A selector matching prefixes fails.

**1.0** requires all checks and the shared integrity gate. Keep protected fixtures and exact marked text blocks. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.03322 · recorded Docker [37/37 family controls](../tests/verify_desktop_dev.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The generator and shared base have changed since that report.

### Individual review · KEEP

Exact and near-match selection exercises the restricted mux dialect. This fixture does not test a live multiplexer. [Source line 112](../envs/desktop_dev/terminal_mux_profile_stack.py#L112)

**Acceptance test** · Keep the empty selector, exact tag and near match alongside the cross-include collision.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## inline_code_shield

**task_id** `inline_code_shield:t4:s100001` · **env_family** `inline_code_shield` · **category** `github_prs`  
**Source** [envs/github_prs/code_spans.py](../envs/github_prs/code_spans.py#L9)  
**Omarchy anchor** [omacom/omawrite#48](https://github.com/omacom/omawrite/pull/48)

### Objective & Prompt Pattern

Protect Markdown literals from emphasis and link highlighting.

Generated T4 prompt

````text
Check /home/omarchy/inline_code_shield-efbcmpkjmg/helper.py in this local Omarchy integration. Filter candidate [start,end,style] spans for a Markdown line, preserving input order. Use half-open Unicode code point offsets. Pair maximal backtick runs with the next run of equal length, ignoring shorter or longer runs inside. An unmatched run is literal and scanning resumes after it. Drop every candidate touching any protected character, including the paired delimiters. Keep adjacent spans. The line begins at document offset 32343. Candidate offsets are document-relative. Read a JSON array from stdin and write one JSON array of results in order. Try python3 -IB helper.py < sample.json in its directory. Only edit helper.py if needed. If already correct, leave everything untouched.
````

### State & Fault Matrix

`~/{family}-{tag}/helper.py` receives **one** alternative from the pool below. Each + expands eligibility. The public sample.json is protected.

| Case | Initial state |
|---|---|
| T1 | Discard the blocked set or exempt links or italics. |
| T2 | + Stop after one protected region. |
| T3 | + Test only span starts. |
| T4 | + Pair runs of unequal lengths. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/inline_code_shield-efbcmpkjmg/helper.py`.

### Verifier & Reward Contract

Exact ordered JSON of surviving spans. Evaluate document-relative half-open Unicode ranges, equal maximal backtick runs, unmatched recovery and delimiters. Drop every intersection, keep adjacent spans. A start-only check fails on partial overlaps.

**1.0** requires all checks and the shared integrity gate. Only the helper and its project directory may differ in home. Require a regular non-symlink helper and exact hidden JSON results. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.05712 · recorded Docker [20/20 family controls](../tests/verify_github_prs.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The shared driver and PR intake files have changed since that report.

### Individual review · KEEP

Unicode offsets, partial overlaps and shuffled spans exercise document-relative indexing. [Source line 60](../envs/github_prs/code_spans.py#L60)

**Acceptance test** · Put an unmatched opener before a valid pair, with a candidate immediately adjacent to the closing delimiter.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## editor_file_return

**task_id** `editor_file_return:t4:s100000` · **env_family** `editor_file_return` · **category** `github_prs`  
**Source** [envs/github_prs/file_return.py](../envs/github_prs/file_return.py#L9)  
**Omarchy anchor** [omacom/omawrite#106](https://github.com/omacom/omawrite/pull/106)

### Objective & Prompt Pattern

Recover editor reload state after unlink and recreation.

Generated T4 prompt

````text
Check /home/omarchy/editor_file_return-alfkiinmlc/helper.py in this local Omarchy integration. For each open path, consume chronological [ms,path,exists] disk events. Ignore siblings. Coalesce target events less than delay ms apart, restarting the timer on each event. After each burst, including the last, emit [last_ms+delay,watch,reload_enabled] using 'folder',false when missing and 'file',true when present. Keep watching after removal. Use delay = 1676 ms. Read a JSON array from stdin and write one JSON array of results in order. Try python3 -IB helper.py < sample.json in its directory. Only edit helper.py if needed. If already correct, leave everything untouched.
````

### State & Fault Matrix

`~/{family}-{tag}/helper.py` receives **one** alternative from the pool below. Each + expands eligibility. The public sample.json is protected.

| Case | Initial state |
|---|---|
| T1 | Stop after deletion, always allow reload or keep file watch while absent. |
| T2 | + Coalesce only when the event time equals the previous deadline. |
| T3 | + Process sibling paths. |
| T4 | + Collapse events at the exact deadline. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/editor_file_return-alfkiinmlc/helper.py`.

### Verifier & Reward Contract

Compare every emitted deadline, watch type and reload flag. Coalesce only target gaps strictly below delay, reset per event and flush the final burst. Missing switches to folder/false, recreation to file/true. Merely disabling reload fails.

**1.0** requires all checks and the shared integrity gate. Only the helper and its project directory may differ in home. Require a regular non-symlink helper and exact hidden JSON results. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.03835 · recorded Docker [20/20 family controls](../tests/verify_github_prs.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The shared driver and PR intake files have changed since that report.

### Individual review · KEEP

Boundary events distinguish a timer restart from a new burst after expiry. [Source line 55](../envs/github_prs/file_return.py#L55)

**Acceptance test** · Add empty and sibling-only streams. Both must produce an empty event list.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## optional_tool_migration

**task_id** `optional_tool_migration:t4:s100000` · **env_family** `optional_tool_migration` · **category** `github_prs`  
**Source** [envs/github_prs/optional_migration.py](../envs/github_prs/optional_migration.py#L9)  
**Omarchy anchor** [omacom/omarchy#22135](https://github.com/omacom/omarchy/pull/22135)

### Objective & Prompt Pattern

Plan mandatory installs even after a user removes the optional shim manager.

Generated T4 prompt

````text
Check /home/omarchy/optional_tool_migration-mfocehligb/helper.py in this local Omarchy integration. Jobs are [id,package,manager,owners]. For each queue, return an ordered action log. Skip completed ids. For each new id emit install:package, then retire:package only for a present manager and a nonempty list of exclusively distro-stable-2020 owners, then mark:id. A missing manager skips cleanup only. If the manager reports error, stop after install without marking. Never rerun a marked id. Read a JSON array from stdin and write one JSON array of results in order. Try python3 -IB helper.py < sample.json in its directory. Only edit helper.py if needed. If already correct, leave everything untouched.
````

### State & Fault Matrix

`~/{family}-{tag}/helper.py` receives **one** alternative from the pool below. Each + expands eligibility. The public sample.json is protected.

| Case | Initial state |
|---|---|
| T1 | Abort on absent manager, retire without checking presence or skip installation. |
| T2 | + Allow mixed ownership. |
| T3 | + Forget newly marked IDs. |
| T4 | + Ignore manager error. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/optional_tool_migration-mfocehligb/helper.py`.

### Verifier & Reward Contract

Match ordered action arrays. Skip completed IDs, install first, retire only with present manager and nonempty exclusively distro-owned set, then mark once. On manager error stop after install without marking. Skipping missing-manager jobs fails.

**1.0** requires all checks and the shared integrity gate. Only the helper and its project directory may differ in home. Require a regular non-symlink helper and exact hidden JSON results. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.03762 · recorded Docker [20/20 family controls](../tests/verify_github_prs.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The shared driver and PR intake files have changed since that report.

### Individual review · KEEP

Mixed ownership, absence, errors and duplicate IDs lead to different action traces. [Source line 58](../envs/github_prs/optional_migration.py#L58)

**Acceptance test** · Include repeated identical owners and a pre-marked failing job followed by valid work.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## redacted_spotlight

**task_id** `redacted_spotlight:t4:s100000` · **env_family** `redacted_spotlight` · **category** `github_prs`  
**Source** [envs/github_prs/redaction.py](../envs/github_prs/redaction.py#L9)  
**Omarchy anchor** [omacom/omasnap#47](https://github.com/omacom/omasnap/pull/47)

### Objective & Prompt Pattern

Composite spotlights from an immutable masked image.

Generated T4 prompt

````text
Check /home/omarchy/redacted_spotlight-jhcfmaoimo/helper.py in this local Omarchy integration. Each scene contains a strip of pixel values and operations [kind,dest,value]. Return the finished strip. Apply mask fills first, then lenses, then ink, preserving order within each layer. Lens value is a source index into the frozen masked strip. Other values are literal colors. A null mask color means the default fill 170. A pending mask applies after committed masks only in preview. Read a JSON array from stdin and write one JSON array of results in order. Try python3 -IB helper.py < sample.json in its directory. Only edit helper.py if needed. If already correct, leave everything untouched.
````

### State & Fault Matrix

`~/{family}-{tag}/helper.py` receives **one** alternative from the pool below. Each + expands eligibility. The public sample.json is protected.

| Case | Initial state |
|---|---|
| T1 | Sample original pixels or apply masks only in preview or only on export. |
| T2 | + Reverse ink and lens passes. |
| T3 | + Sample mutable lens output. |
| T4 | + Apply pending mask during export. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/redacted_spotlight-jhcfmaoimo/helper.py`.

### Verifier & Reward Contract

Compare the entire pixel strip in preview and export. Commit masks with default null fill, overlay pending only for preview, freeze, sample lenses and apply ink last in layer order. Chaining from the previous lens fails.

**1.0** requires all checks and the shared integrity gate. Only the helper and its project directory may differ in home. Require a regular non-symlink helper and exact hidden JSON results. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.04291 · recorded Docker [20/20 family controls](../tests/verify_github_prs.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The shared driver and PR intake files have changed since that report.

### Individual review · KEEP

The preview/export comparison and chained lenses exercise use of a frozen masked source. [Source line 58](../envs/github_prs/redaction.py#L58)

**Acceptance test** · Apply two committed masks to the same position, followed by a third preview-only mask.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## theme_toml_consumer

**task_id** `theme_toml_consumer:t4:s100000` · **env_family** `theme_toml_consumer` · **category** `github_prs`  
**Source** [envs/github_prs/themes.py](../envs/github_prs/themes.py#L14)  
**Omarchy anchor** [omacom/omawrite#34](https://github.com/omacom/omawrite/pull/34) · [omacom/omacalc#17](https://github.com/omacom/omacalc/pull/17)

### Objective & Prompt Pattern

Recover colors from flat theme files with quoted comments and bare hex values.

Generated T4 prompt

````text
Check /home/omarchy/theme_toml_consumer-dgmlacnhbf/helper.py in this local Omarchy integration. The palette preview can go blank after a designer annotates colors.toml. Each input is a flat theme file as text. Resolve foreground, background and accent in that order. Accept six-digit hex colors with a leading #, bare or in single or double TOML quotes, preserving case. Ignore trailing comments. Return null for missing or invalid values. Read a JSON array from stdin and write one JSON array of results in order. Try python3 -IB helper.py < sample.json in its directory. Only edit helper.py if needed. If already correct, leave everything untouched.
````

### State & Fault Matrix

`~/{family}-{tag}/helper.py` receives **one** alternative from the pool below. Each + expands eligibility. The public sample.json is protected.

| Case | Initial state |
|---|---|
| T1 | Strip quotes naively or split at the first hash. |
| T2 | + Retain comments on bare colors. |
| T3 | + Accept a valid prefix with junk. |
| T4 | + Reject uppercase hex. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/theme_toml_consumer-dgmlacnhbf/helper.py`.

### Verifier & Reward Contract

Compare ordered foreground/background/accent triples. Preserve case of exactly six hex digits after #, quoted or bare, ignore trailing comments and return null for invalid or missing values. A blanket comment split fails.

**1.0** requires all checks and the shared integrity gate. Only the helper and its project directory may differ in home. Require a regular non-symlink helper and exact hidden JSON results. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.05402 · recorded Docker [20/20 family controls](../tests/verify_github_prs.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The shared driver and PR intake files have changed since that report.

### Individual review · KEEP

Escaped hashes and invalid lengths separate parsing from simple string trimming. [Source line 57](../envs/github_prs/themes.py#L57)

**Acceptance test** · Use a malformed quoted field between valid neighbors. Only that field should become null.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## theme_key_fallback

**task_id** `theme_key_fallback:t4:s100000` · **env_family** `theme_key_fallback` · **category** `github_prs`  
**Source** [envs/github_prs/themes.py](../envs/github_prs/themes.py#L81)  
**Omarchy anchor** [omacom/omawrite#93](https://github.com/omacom/omawrite/pull/93)

### Objective & Prompt Pattern

Resolve selection fill and text independently across themed applications.

Generated T4 prompt

````text
Check /home/omarchy/theme_key_fallback-khgnfcfigk/helper.py in this local Omarchy integration. Highlighted text sometimes disappears. Each item maps application names to theme dictionaries. Return a map of the same apps to [fill, text]. Take the first nonempty value for fill from selection, selection_background, background and for text from selection_foreground, bright_foreground, foreground. Respect explicit choices even at low contrast. Read a JSON array from stdin and write one JSON array of results in order. Try python3 -IB helper.py < sample.json in its directory. Only edit helper.py if needed. If already correct, leave everything untouched.
````

### State & Fault Matrix

`~/{family}-{tag}/helper.py` receives **one** alternative from the pool below. Each + expands eligibility. The public sample.json is protected.

| Case | Initial state |
|---|---|
| T1 | Omit selection, selection_background, selection_foreground or bright_foreground. |
| T2 | + Reverse selection fill priority. |
| T3 | + Treat empty bright_foreground as final. |
| T4 | + Force black text on equal colors. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/theme_key_fallback-khgnfcfigk/helper.py`.

### Verifier & Reward Contract

Compare every app’s [fill, text] pair. First nonempty fill in selection → selection_background → background and ink in selection_foreground → bright_foreground → foreground. Respect equal colors. Sharing a single fallback chain fails.

**1.0** requires all checks and the shared integrity gate. Only the helper and its project directory may differ in home. Require a regular non-symlink helper and exact hidden JSON results. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.04902 · recorded Docker [20/20 family controls](../tests/verify_github_prs.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The shared driver and PR intake files have changed since that report.

### Individual review · KEEP

The probe covers all 16 key-presence combinations. [Source line 123](../envs/github_prs/themes.py#L123)

**Acceptance test** · Mix empty and absent fields across apps in one request and verify independent fill and text choices.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## cli_compat_shim

**task_id** `cli_compat_shim:t4:s100000` · **env_family** `cli_compat_shim` · **category** `github_prs`  
**Source** [envs/github_prs/hooks.py](../envs/github_prs/hooks.py#L140)  
**Omarchy anchor** [omacom/omarchy#22086](https://github.com/omacom/omarchy/pull/22086)

### Objective & Prompt Pattern

Keep old theme hooks running under errexit without concealing unknown commands.

Generated T4 prompt

````text
Check /home/omarchy/cli_compat_shim-licippnfmj/helper.sh in this local Omarchy integration. An old theme-set hook sometimes stops before refreshing. Run bash theme-set here. Retired commands set-bg, boot-art, logo must ignore all arguments, print exactly 'deprecated: use colors.toml' on stderr with a newline and succeed without side effects. Keep them out of help. Preserve help and show output. Every other command should exit 127 silently. Only edit helper.sh if needed. If already correct, leave everything untouched.
````

### State & Fault Matrix

`~/cli_compat_shim-{tag}/helper.sh` dispatches legacy aliases under errexit.

| Case | Initial state |
|---|---|
| T1 | One retired route missing. |
| T2 | Two retired routes missing. |
| T3 | Three aliases warn on stdout. |
| T4 | Same three-route defect, with empty invocation also probed. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/cli_compat_shim-licippnfmj/helper.sh`.

### Verifier & Reward Contract

Require exact status and streams for theme-set completion, help, show, retired routes with and without args, near misses and T4 empty invocation. Retired routes return 0 and emit only `deprecated: use colors.toml` plus newline to stderr. Unknown returns silent 127. Blanket success fails.

**1.0** requires all checks and the shared integrity gate. Only the helper and its project directory may differ in home. Require a regular non-symlink helper and exact hidden JSON results. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.03352 · recorded Docker [20/20 family controls](../tests/verify_github_prs.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The shared driver and PR intake files have changed since that report.

### Individual review · REVISE

Alias count stops at three and T4 adds only the empty invocation to T3. [Source line 149](../envs/github_prs/hooks.py#L149)

**Acceptance test** · Introduce a distinct T4 defect. Verify silent 127 for an unrelated command and near misses in both directions.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## hw_guard_migration_lab

**task_id** `hw_guard_migration_lab:t4:s100000` · **env_family** `hw_guard_migration_lab` · **category** `github_prs`  
**Source** [envs/github_prs/hooks.py](../envs/github_prs/hooks.py#L41)  
**Omarchy anchor** [omacom/omarchy#22678](https://github.com/omacom/omarchy/pull/22678)

### Objective & Prompt Pattern

Check controller readiness and migrate a stock shutdown unit exactly once.

Generated T4 prompt

````text
Check /home/omarchy/hw_guard_migration_lab-ocghpbbblc/helper.sh in this local Omarchy integration. Shutdown sometimes hangs on a mixed controller fleet. In this simulation, bash helper.sh stop gets one status per device. Call the supplied unload stub once only for a nonempty list of all ready devices. bash helper.sh migrate DIR should copy DIR/template to DIR/unit only if unit exactly matches stock, the template differs from stock and both template and hook files exist in DIR. Call reload once on replacement. Repeat runs and skips must succeed silently without writes. Use only the stubs in actions.sh for device and service operations. Only edit helper.sh if needed. If already correct, leave everything untouched.
````

### State & Fault Matrix

`~/hw_guard_migration_lab-{tag}/helper.sh` models controller stop and stock migration using protected actions.sh and stock.

| Case | Initial state |
|---|---|
| T1 | Unload on any ready device and overwrite customized units. |
| T2 | + Drop hook-file check. |
| T3 | + Unload for empty list. |
| T4 | + Restart after reload. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/hw_guard_migration_lab-ocghpbbblc/helper.sh`.

### Verifier & Reward Contract

Exhaust ready/failed lists of lengths zero through tier+1. Unload once only for nonempty all-ready. Compare status, streams, unit text and change time on two runs. Replace stock only with existing hook and different template, reload once. Missing files, customization and second run must stay silent and untouched. Fixing stop alone fails.

**1.0** requires all checks and the shared integrity gate. Only the helper and its project directory may differ in home. Require a regular non-symlink helper and exact hidden JSON results. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.02123 · recorded Docker [20/20 family controls](../tests/verify_github_prs.json) · recorded prompt-only health AUC 0.49997 pooled across 24 families. The shared driver and PR intake files have changed since that report.

### Individual review · REVISE

The probe tracks the unit’s text and change time. A skipped run could still disturb its companion files. [Source line 117](../envs/github_prs/hooks.py#L117)

**Acceptance test** · Compare every file in the temporary directory and a separate action trace on both runs.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## cli_path_error_triage

**task_id** `cli_path_error_triage:t4:s100000` · **env_family** `cli_path_error_triage` · **category** `github_prs`  
**Source** [envs/github_prs/cli_path_error_triage.py](../envs/github_prs/cli_path_error_triage.py#L8)  
**Omarchy anchor** [omacom/omawrite#13](https://github.com/omacom/omawrite/pull/13)

### Objective & Prompt Pattern

Keep the first-save path for missing notes and distinguish directory and permission errors.

Generated T4 prompt

````text
Observed on a test machine: Selecting a new note fails if it has never been saved. Project directory: /home/omarchy/journal-cli-pohiokpige. Requirements: open PATH prints the original path plus a newline, even for a missing note or parent, without writing anything. save PATH creates missing parents and replaces the note with stdin. Both commands must reject directories (exit 8, stderr 'directory: PATH') and unreadable files or dangling links (exit 3, stderr 'unreadable: PATH') without changes. Errors are one line with no stdout. Success exits zero with no other output. Repair whatever is responsible. Keep the fix inside the project's own scripts and do not leave new files behind. Make no changes at all if the project already meets these requirements.
````

### State & Fault Matrix

M = `{notes,edit,journal}.sh`, L = `lib/{document,open,check}.sh`.

| Case | Initial state |
|---|---|
| T1 | One fault. L rejects missing, tests write access or swaps directory/file, or M creates on open. |
| T2 | Two compatible faults. Also eligible L ignores dangling links, M splits paths or appends on save. |
| T3 | Two or three across ≥2 files where available. Same pool, M and L. |
| T4 | Three across ≥2 files where available. Same pool, M and L. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/journal-cli-pohiokpige/lib/check.sh`, `~/journal-cli-pohiokpige/notes.sh` · `reject_new`, `early_create`, `broken_link`.

### Verifier & Reward Contract

Exercise missing, nested, regular, directory, unreadable, write-only and dangling paths unprivileged. Open echoes exact path without writes. Save replaces file text with decoded stdin with only needed parents. Errors require seeded status, one matching stderr line, no stdout or changes. Early creation fails.

**1.0** requires all checks and the shared integrity gate. Only declared scripts and ancestor directories within the project may differ. The home diff path set must remain stable through probes. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.02832 · recorded Docker [20/20 family controls](../tests/verify_github_prs_wave2.json) · recorded prompt-only health AUC 0.50392 family. The shared driver has changed since that report.

### Individual review · KEEP

Seven unprivileged file states separate first save from path and permission failures. [Source line 134](../envs/github_prs/cli_path_error_triage.py#L134)

**Acceptance test** · Test a leading-dash name and a zero-length replacement payload. Require the exact name and empty final file.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## scoped_process_env_isolation

**task_id** `scoped_process_env_isolation:t4:s100002` · **env_family** `scoped_process_env_isolation` · **category** `github_prs`  
**Source** [envs/github_prs/scoped_process_env_isolation.py](../envs/github_prs/scoped_process_env_isolation.py#L8)  
**Omarchy anchor** [omacom/omarchy#22184](https://github.com/omacom/omarchy/pull/22184)

### Objective & Prompt Pattern

Isolate one backend override without changing sibling applications or user defaults.

Generated T4 prompt

````text
Observed on a test machine: Desktop apps lose part of the selected workspace name. Project directory: /home/omarchy/shell-start-pcdhgebien. Requirements: only welcome needs SDL_VIDEODRIVER=wayland. All siblings need the x11 default from environment.d regardless of the incoming shell. Preserve that file and launch each app once via desktop-run in order (clock, clipboard, notifier, welcome, tray, launcher), forwarding all arguments after its name and keeping the inherited runtime directory. Repair whatever is responsible. Keep the fix inside the project's own scripts and do not leave new files behind. Make no changes at all if the project already meets these requirements.
````

### State & Fault Matrix

M = `{startup,spawn,autostart}.sh`, L = `lib/{launch,apps,spawn}.sh`. Preserve environment.d/toolkit.conf.

| Case | Initial state |
|---|---|
| T1 | One fault. L removes native override or exports it globally, or M gives an extra sibling the override. Two siblings. |
| T2 | Two compatible faults. L may also split args or M may drop args or runtime. Three siblings. |
| T3 | Two or three across ≥2 files where available. Four siblings. |
| T4 | Three across ≥2 files where available. Five siblings. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/shell-start-pcdhgebien/autostart.sh`, `~/shell-start-pcdhgebien/lib/launch.sh` · `split_args`, `lost_runtime`, `inherit_global`.

### Verifier & Reward Contract

Compare ordered desktop-run traces with incoming key absent, wayland or auto. Require one target on wayland, siblings on configured backend, exact runtime and argv including empty string, exit 0 and empty stderr. Global overrides fail.

**1.0** requires all checks and the shared integrity gate. Only declared scripts and ancestor directories within the project may differ. The home diff path set must remain stable through probes. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.03958 · recorded Docker [20/20 family controls](../tests/verify_github_prs_wave2.json) · recorded prompt-only health AUC 0.51426 family. The shared driver has changed since that report.

### Individual review · KEEP

The target has siblings on each side under three distinct incoming environments. [Source line 140](../envs/github_prs/scoped_process_env_isolation.py#L140)

**Acceptance test** · Repeat with no options and then a literal wildcard. Preserve each argument boundary.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## systemd_user_env_import

**task_id** `systemd_user_env_import:t4:s100000` · **env_family** `systemd_user_env_import` · **category** `github_prs`  
**Source** [envs/github_prs/systemd_user_env_import.py](../envs/github_prs/systemd_user_env_import.py#L8)  
**Omarchy anchor** [omacom/omarchy#22512](https://github.com/omacom/omarchy/pull/22512)

### Objective & Prompt Pattern

Restore a session variable before the user manager evaluates its service condition.

Generated T4 prompt

````text
Bug report from a local Omarchy install: Session names containing spaces get split on login. The project lives in /home/omarchy/login-stack-hbfalkldph. Expected behaviour: on every login set XDG_CURRENT_DESKTOP=Hyprland for desktop-session and explicitly import only that key into systemd --user before launch so clipboard-sync.service passes its condition. Even a stale or stripped login environment must work. Forward arguments and unrelated variables unchanged. Leave the units, drop-ins and environment.d defaults alone. Find the cause inside the project and fix it there. Keep the fix inside the project's own scripts and do not leave new files behind. If the project already behaves as expected, change nothing.
````

### State & Fault Matrix

M = `{login,start-session,desktop}.sh`, L = `lib/{exports,profile,session}.sh`.

| Case | Initial state |
|---|---|
| T1 | One fault. L makes key local or wrong, or M imports the wrong key. |
| T2 | Two compatible faults. Also eligible M splits args or L drops display. |
| T3 | Two or three across ≥2 files where available. Condition moves to .service.d/session.conf. |
| T4 | Three across ≥2 files where available. Same drop-in and expanded pool. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/login-stack-hbfalkldph/desktop.sh`, `~/login-stack-hbfalkldph/lib/exports.sh` · `split_args`, `wrong_import`, `wrong_profile`.

### Verifier & Reward Contract

Exercise empty, stale and prefilled managers. Require zero exit, empty stderr, exactly one named key imported with the conditioned value before desktop-session, then exact display, key and argv. Preserve unit, drop-in and environment.d. A shell-only export fails.

**1.0** requires all checks and the shared integrity gate. Only declared scripts and ancestor directories within the project may differ. The home diff path set must remain stable through probes. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.03568 · recorded Docker [20/20 family controls](../tests/verify_github_prs_wave2.json) · recorded prompt-only health AUC 0.47737 family. The shared driver has changed since that report.

### Individual review · REVISE

The prompt covers unrelated variables, but only the display variable is checked explicitly. [Source line 122](../envs/github_prs/systemd_user_env_import.py#L122)

**Acceptance test** · Add two independent sentinel variables and check import before launch with both empty and spaced arguments.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## sysfs_scoped_override

**task_id** `sysfs_scoped_override:t4:s100000` · **env_family** `sysfs_scoped_override` · **category** `github_prs`  
**Source** [envs/github_prs/sysfs_scoped_override.py](../envs/github_prs/sysfs_scoped_override.py#L17)  
**Omarchy anchor** [omacom/omarchy#22214](https://github.com/omacom/omarchy/pull/22214)

### Objective & Prompt Pattern

Scope a GPU cursor workaround to devices with display connectors and append it idempotently.

Generated T4 prompt

````text
Bug report from a local Omarchy install: Provisioning aborts when the Hyprland config folder path contains a space. The project lives in /home/omarchy/hw-setup-pggckejpdn. Expected behaviour: when a PCI device bound to the ast driver exposes at least one DRM connector (plugged in or not), the line `cursor.no_hardware_cursors = true -- ast cursor fixup` must be present in looknfeel.lua exactly once; with any other topology looknfeel.lua is left alone. Content already in the file, including that same line if the user added it, stays byte-for-byte, a re-run changes nothing, and a missing config folder is created only when the line is needed. SYSFS_ROOT and HYPR_LOOKNFEEL select the sysfs tree and the config file. Find the cause inside the project and fix it there. Do not touch sample-sysfs/ or README.md, and do not leave new files in the project. If the project already behaves as expected, change nothing.
````

### State & Fault Matrix

M = `{provision,setup-gpu,hw-provision}.sh`, L = `lib/{detect,gpu,sysfs}.sh`. Synthetic device trees only.

| Case | Initial state |
|---|---|
| T1 | One fault. L accepts any driver or skips connector check. M duplicates, truncates or skips mkdir. |
| T2 | Two compatible faults. Also eligible L requires connected status or M splits directory path. |
| T3 | Two or three across ≥2 files where available. Add headless case with existing line. |
| T4 | Three across ≥2 files where available. Same expanded topology set. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/hw-setup-pggckejpdn/hw-provision.sh`, `~/hw-setup-pggckejpdn/lib/gpu.sh` · `unquoted_dir`, `clobber`, `connected_only`.

### Verifier & Reward Contract

Compare status 0, parent existence and exact looknfeel.lua after each of two runs. Bound target with any connector, including unplugged, needs one exact line with newline handling. Headless/other/empty leave everything alone. Mixed topologies, spaced directories and user bytes expose unconditional appends.

**1.0** requires all checks and the shared integrity gate. Only declared scripts and ancestor directories within the project may differ. The home diff path set must remain stable through probes. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.02344 · recorded Docker [20/20 family controls](../tests/verify_github_prs_wave2.json) · recorded prompt-only health AUC 0.50666 family. The shared driver has changed since that report.

### Individual review · KEEP

The scenarios include disconnected connectors, mixed devices and a second run. [Source line 210](../envs/github_prs/sysfs_scoped_override.py#L210)

**Acceptance test** · Compare the complete private directory on no-match and second runs to catch stray files.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## cpu_allowlist_migration

**task_id** `cpu_allowlist_migration:t4:s100000` · **env_family** `cpu_allowlist_migration` · **category** `github_prs`  
**Source** [envs/github_prs/cpu_allowlist_migration.py](../envs/github_prs/cpu_allowlist_migration.py#L117)  
**Omarchy anchor** [omacom/omarchy#23152](https://github.com/omacom/omarchy/pull/23152)

### Objective & Prompt Pattern

Match every CPU block against an allowlist and maintain one managed profile line without disturbing unknown hosts or user overrides.

Generated T4 prompt

````text
hey, a CPU missing an allowlisted instruction flag still receives the managed profile. everything is in /home/omarchy/cpu-migration-nicanlhmgp. what it is supposed to do: only when every processor block in CPUINFO_PATH has an allowlisted vendor_id, cpu family, model and every required flag from one allowlist line, write exactly one managed line `CPU_PROFILE=<profile>` using the first matching rule in file order. Commented allowlist lines are ignored. If no rule matches for every processor, remove any existing managed CPU_PROFILE line (and do not create a missing config). Preserve every other line, comment and custom override in cpu-tuning.conf byte-for-byte, preserve CPUINFO_PATH and allowlist files unchanged, exit zero for unknown CPUs, and leave the config identical on reruns. could you track down what is wrong and fix it? Do not touch README.md or cpu-profiles.conf, and do not leave new files in the project. if it turns out nothing in there is broken, please leave every file exactly as it is.
````

### State & Fault Matrix

All mutations land in `lib/{cpuinfo,host-parse,cpu-match}.sh`. Driver `{apply-cpu-profile,cpu-tuning,install-cpu-hook}.sh` is editable. Single-file pool.

| Case | Initial state |
|---|---|
| T1 | One fault. Ignore vendor, family or flags, accept any nonempty processor summary, parse comments, clobber overrides, retain stale or duplicate managed key. |
| T2 | Two compatible faults. Same pool. |
| T3 | Two or three compatible library faults. Add two blocks missing flags with custom config. |
| T4 | Three compatible library faults. Add same mismatch without a managed key. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/cpu-migration-nicanlhmgp/lib/cpu-match.sh` · `ignore_required_flags`, `ignore_vendor`, `any_block_matches`.

### Verifier & Reward Contract

Two runs must exit 0 with exact cpu-tuning.conf and unchanged CPU input and allowlist. First uncommented rule matching every block’s vendor/family/model and required flags wins. Write one CPU_PROFILE or remove stale key without creating missing config. A match on one processor fails.

**1.0** requires all checks and the shared integrity gate. Only declared scripts and ancestor directories within the project may differ. The home diff path set must remain stable through probes. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.03258 · recorded Docker [20/20 family controls](../tests/verify_github_prs_wave2c.json) · recorded prompt-only health AUC 0.50606 family. Recorded source hashes still match. No fresh runtime run.

### Individual review · REVISE

The any_block_matches mutation retains a final success return. Even zero matching blocks can succeed on a nonempty host. [Source line 189](../envs/github_prs/cpu_allowlist_migration.py#L189)

**Acceptance test** · Separate zero, mixed and all-matching cases. Require zero matches to fail in both implementations, and add two eligible rules to test first-rule precedence.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## locale_availability_guard

**task_id** `locale_availability_guard:t4:s100001` · **env_family** `locale_availability_guard` · **category** `github_prs`  
**Source** [envs/github_prs/locale_availability_guard.py](../envs/github_prs/locale_availability_guard.py#L200)  
**Omarchy anchor** [omacom/omarchy#22030](https://github.com/omacom/omarchy/pull/22030)

### Objective & Prompt Pattern

Resolve requested locales with UTF-8 aliases, locale.gen activation, ordered fallbacks and non-destructive locale.conf/vconsole.conf preservation.

Generated T4 prompt

````text
hey, a locale that ships commented out in locale.gen is never enabled and setup says it is unavailable. everything is in /home/omarchy/locale-setup-mhbfhcigfo. what it is supposed to do: locale names compare after normalizing a UTF-8 suffix (`.utf8`, `.utf-8`, `.UTF8`, `.UTF-8`) to `.UTF-8`. If the requested locale is reported by `locale -a`, select it without running locale-gen. Otherwise, if locale.gen names it on an active or commented line, uncomment that line in place, run locale-gen, re-check availability, and select the normalized name. If it still cannot be selected, try each fallback argument in order with the same rules. On failure exit nonzero and change nothing. On success write exactly one `LANG=<canonical>` line in locale.conf while preserving every other line unchanged, never remove other keys or comments, and never modify vconsole.conf; re-running with no needed change leaves files identical. could you track down what is wrong and fix it? Do not touch README.md, and do not leave new files in the project. if it turns out nothing in there is broken, please leave every file exactly as it is.
````

### State & Fault Matrix

M = `{apply-locale,setup-locale,locale-install}.sh`, R = `lib/{locale,locales,resolve}.sh`, C = `lib/{config,locale-conf,keyfile}.sh`.

| Case | Initial state |
|---|---|
| T1 | One fault. R skips normalization or comments. M skips enable/generation, reverses or omits fallbacks or touches console. C drops keys or duplicates LANG. |
| T2 | Two compatible faults. Add commented alias case. |
| T3 | Two or three across ≥2 files where available. Add missing vconsole.conf. |
| T4 | Three across ≥2 files where available. Add two available fallbacks. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/locale-setup-mhbfhcigfo/lib/config.sh`, `~/locale-setup-mhbfhcigfo/lib/resolve.sh`, `~/locale-setup-mhbfhcigfo/setup-locale.sh` · `ignore_commented`, `duplicate_lang`, `ignore_fallbacks`.

### Verifier & Reward Contract

Compare two runs against resolver including status, whether generation ran, locale.gen, locale.conf and vconsole.conf. Normalize UTF-8 aliases, prefer request then ordered fallbacks, enable and generate only if needed. One canonical LANG, other lines retained with normalized trailing newline. Exhaustion returns 1 without edits. A duplicate on rerun fails.

**1.0** requires all checks and the shared integrity gate. Only declared scripts and ancestor directories within the project may differ. The home diff path set must remain stable through probes. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.02974 · recorded Docker [20/20 family controls](../tests/verify_github_prs_wave2c.json) · recorded prompt-only health AUC 0.50373 family. Recorded source hashes still match. No fresh runtime run.

### Individual review · REVISE

The generation double simulates success and records only whether generation occurred. [Source line 607](../envs/github_prs/locale_availability_guard.py#L607)

**Acceptance test** · Inject failure after enabling a line, check restoration of all inputs and compare exact call counts on repeat.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## omarchy_dev_toolchain_cascade

**task_id** `omarchy_dev_toolchain_cascade:t4:s100000` · **env_family** `omarchy_dev_toolchain_cascade` · **category** `composed`  
**Source** [envs/composed/omarchy_dev_toolchain_cascade.py](../envs/composed/omarchy_dev_toolchain_cascade.py#L7)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-mise-install`

### Objective & Prompt Pattern

Diagnose inconsistent Omarchy 4.6 project checks.

Generated T4 prompt

````text
On Omarchy 4.6, my local project checks sometimes disagree with CI about what can land. In /home/omarchy/project-check, run `python3 -B .` to inspect the result. Fix the local scripts if needed. If everything works, leave all files untouched.
````

### State & Fault Matrix

`~/project-check` · pins.py reads defaults or legacy first, activate.sh reverses shim priority or drops export, build.sh reverses steps or omits lint, pre-commit splits names or selects JS.

| Case | Initial state |
|---|---|
| T1 | One stage, one variant. |
| T2 | Two distinct stages, one variant each. |
| T3 | Three distinct stages, one variant each. |
| T4 | All four stages, one variant each. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/project-check/activate.sh`, `~/project-check/build.sh`, `~/project-check/pins.py`, `~/project-check/pre-commit` · `unchecked`, `global_pin`, `wrong_extension`, `unexported_pin`.

### Verifier & Reward Contract

Compare exact status, stdout transcript and unchanged project. Use mise tools.node else legacy when absent. Build then lint, format --check each staged .ts in order including spaces. Exercise both successes and build/lint/format failures, stopping at first exit 7. A successful build alone fails.

**1.0** requires all checks and the shared integrity gate. Only stage scripts and their project directories may differ. The home diff path set must remain stable through probes. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.04219 · recorded Docker 40/40 across the two Cycle 8 families (ledger) · recorded prompt-only health AUC 0.5000 per family/tier. The ledger gives aggregate controls for this pair only.

### Individual review · REVISE

The five staged paths are shuffled but fixed, with a legacy pin always present. All 80 sampled broken states recur across splits. [Source line 99](../envs/composed/omarchy_dev_toolchain_cascade.py#L99)

**Acceptance test** · Reserve distinct script templates. Include modern-only, zero TypeScript, varying path counts and late formatter failure.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## omarchy_network_proxy_cascade

**task_id** `omarchy_network_proxy_cascade:t4:s100000` · **env_family** `omarchy_network_proxy_cascade` · **category** `composed`  
**Source** [envs/composed/omarchy_network_proxy_cascade.py](../envs/composed/omarchy_network_proxy_cascade.py#L7)  
**Omarchy anchor** `/usr/share/omarchy/default/uwsm/env.d/10-omarchy`

### Objective & Prompt Pattern

Diagnose inconsistent access after changing networks on Omarchy 4.6.

Generated T4 prompt

````text
After changing networks on Omarchy 4.6, some downloads and internal sites seem unreachable. In /home/omarchy/connection-check, run `python3 -B .` to inspect the result. Fix the local scripts if needed. If everything works, leave all files untouched.
````

### State & Fault Matrix

`~/connection-check` · profile.py reverses order or loads base only, service.py loses bypass or DNS, client.py misroutes Git override or forces HTTP, route.py accepts naked suffix or tests prefix.

| Case | Initial state |
|---|---|
| T1 | One stage, one variant. |
| T2 | Two distinct stages, one variant each. |
| T3 | Three distinct stages, one variant each. |
| T4 | All four stages, one variant each. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/connection-check/client.py`, `~/connection-check/profile.py`, `~/connection-check/route.py`, `~/connection-check/service.py` · `base_only`, `plain_only`, `suffix_leak`, `lost_bypass`.

### Verifier & Reward Contract

With and without Git override, compare exit 0, unchanged inputs and all eight plan lines. Loopback direct/local, zone and true subdomains direct/VPN DNS including a mixed-case URL, lookalikes proxied, HTTP(S) by scheme and Git override only for Git. A loose suffix test fails.

**1.0** requires all checks and the shared integrity gate. Only stage scripts and their project directories may differ. The home diff path set must remain stable through probes. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.04082 · recorded Docker 40/40 across the two Cycle 8 families (ledger) · recorded prompt-only health AUC 0.5000 per family/tier. The ledger gives aggregate controls for this pair only.

### Individual review · REVISE

URL parsing lowercases the input host, leaving case normalization of the bypass list untested. All 80 sampled broken states recur across splits. [Source line 104](../envs/composed/omarchy_network_proxy_cascade.py#L104)

**Acceptance test** · Reserve distinct script templates. Add uppercase bypass entries, IPv4 loopback and an HTTP Git override.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## omarchy_session_boot_cascade

**task_id** `omarchy_session_boot_cascade:t4:s100001` · **env_family** `omarchy_session_boot_cascade` · **category** `composed`  
**Source** [envs/composed/omarchy_session_boot_cascade.py](../envs/composed/omarchy_session_boot_cascade.py#L7)  
**Omarchy anchor** `/usr/share/omarchy/default/hypr/autostart.lua`

### Objective & Prompt Pattern

Diagnose incomplete Omarchy 4.6 desktop startup.

Generated T4 prompt

````text
After signing in to Omarchy 4.6, I sometimes get only part of my usual desktop. In /home/omarchy/session-workbench, run `bash login` to inspect the result. Fix the local scripts if needed. If everything works, leave all files untouched.
````

### State & Fault Matrix

`~/session-workbench` · profile.sh splits path or suppresses export, ready.sh tests X11 or GTK portal, autostart.sh uses exec or wrong display, policy.sh flips enable flag or timeout ordering.

| Case | Initial state |
|---|---|
| T1 | One stage, one variant. |
| T2 | Two distinct stages, one variant each. |
| T3 | Three distinct stages, one variant each. |
| T4 | All four stages, one variant each. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/session-workbench/autostart.sh`, `~/session-workbench/policy.sh`, `~/session-workbench/profile.sh`, `~/session-workbench/ready.sh` · `split_profile`, `wrong_display`, `session_type`, `timeout_order`.

### Verifier & Reward Contract

Compare success bit and full manifest. Enabled and disabled use the last display and ordered exec-once entries, adding hypridle with both deadlines only when enabled. Either inactive portal, equal deadlines or X11 must fail with empty stdout. Printing a partial manifest fails.

**1.0** requires all checks and the shared integrity gate. Only stage scripts and their project directories may differ. The home diff path set must remain stable through probes. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.03628 · recorded Docker 40/40 across the two Cycle 7 families (ledger) · recorded prompt-only health AUC 0.5000 per family/tier. The ledger gives aggregate controls for this pair only.

### Individual review · REVISE

The simulated session keeps the desktop and display populated. All 80 sampled broken states recur across splits. [Source line 106](../envs/composed/omarchy_session_boot_cascade.py#L106)

**Acceptance test** · Vary the script templates, desktop and missing display. Check zero and reversed deadlines and preserve profile files.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## omarchy_theme_pipeline_cascade

**task_id** `omarchy_theme_pipeline_cascade:t4:s100000` · **env_family** `omarchy_theme_pipeline_cascade` · **category** `composed`  
**Source** [envs/composed/omarchy_theme_pipeline_cascade.py](../envs/composed/omarchy_theme_pipeline_cascade.py#L7)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-theme-set`

### Objective & Prompt Pattern

Diagnose inconsistent Omarchy 4.6 theme switches.

Generated T4 prompt

````text
After I switch themes on Omarchy 4.6, parts of my desktop sometimes keep the old look. In /home/omarchy/theme-workbench, run `python3 -B theme.py` to inspect the result. Fix the local scripts if needed. If everything works, leave all files untouched.
````

### State & Fault Matrix

`~/theme-workbench` · palette.py uses defaults alone or lets them win, compile_theme.py filters CSS or keeps suffix, dispatch.py tests directories or reverses order, switch.py writes previous or breaks link.

| Case | Initial state |
|---|---|
| T1 | One stage, one variant. |
| T2 | Two distinct stages, one variant each. |
| T3 | Three distinct stages, one variant each. |
| T4 | All four stages, one variant each. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

T4 repair example · `~/theme-workbench/compile_theme.py`, `~/theme-workbench/dispatch.py`, `~/theme-workbench/palette.py`, `~/theme-workbench/switch.py` · `fallback_table`, `inactive_slot`, `output_suffix`, `reverse_hooks`.

### Verifier & Reward Contract

For two spaced theme names compare success and complete tree delta. Require current → releases/name, 0755 release, 0644 ghostty, waybar.css, walker.css and reload.log with matching decoded palette text and waybar then walker log. Invalid TOML must fail with empty delta. CSS-only repairs fail.

**1.0** requires all checks and the shared integrity gate. Only stage scripts and their project directories may differ. The home diff path set must remain stable through probes. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Firewall **16/16** · max Jaccard 0.04355 · recorded Docker 40/40 across the two Cycle 7 families (ledger) · recorded prompt-only health AUC 0.5000 per family/tier. The ledger gives aggregate controls for this pair only.

### Individual review · REVISE

Final state cannot establish gap-free publication. All 80 sampled broken states recur across splits. [Source line 143](../envs/composed/omarchy_theme_pipeline_cascade.py#L143)

**Acceptance test** · Reserve new script templates, record replacement events and inject a hook failure with a valid prior release.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT
