# Omarchy-RL

Train terminal agents to repair Omarchy 4.6.0-1 systems and recognize when the system is already healthy. Choose from **50 procedural families** or start with [100 calibrated Harbor 0.18.0 training tasks](releases/omarchy-rl-100-v1/).

**Training only.** [Omarchy-Bench](https://github.com/0xSero/omarchy-bench) is the separate, held-out evaluation benchmark. Keep its tasks, solutions and trajectories out of training. The [firewall](core/firewall.py) enforces disjoint seed ranges, checks identifiers and commits, detects exact and near-copy prompts, and rejects exposed verifier answers. Its pinned [exclusion manifest](core/eval_exclusion_manifest.json) stores identifiers, provenance and fingerprints. The training scores below measure calibration on public tasks.

## Quickstart

Use Python 3.11+ in a fresh virtual environment. Run from the repository root.

```bash
pip install -e .
python -m core.firewall --scan-dir envs --count 1
python -m data_factory.package_release_100
pip install -e '.[test]'
pytest
```

The check draws one training seed per family and tier. The exporter creates `build/omarchy-rl-100-v1/` and a sibling ZIP. Choose a fresh `--out-dir` and `--zip-path` for another run. An offline export generates tasks without live scores. The test suite runs on CPU and skips opt-in Docker checks and checks requiring separately generated datasets.

Start the single-worker HTTP runtime with `python -m core.server`. From another terminal, try `curl http://127.0.0.1:8088/envs`. The [OpenEnv adapter](core/openenv_adapter.py) is available with `pip install -e '.[openenv]'`.

**Running an episode** requires Docker and a prebuilt `omarchy-sandbox:4.6` image with the `omarchy` user and Omarchy 4.6.0-1 installed. Supply that image locally or set `OMARCHY_HOST` to a Docker host reachable over SSH. The image is outside this repository. Harbor verifiers need the repository's `core` and `envs` packages on the verifier's Python path. Set `OMARCHY_GYM_ROOT` to their parent directory (default `/workspace`) in the verifier environment. Keep the verifier, reference solutions and metadata private from the agent.

## How a rollout works

1. [Generators](envs/) turn a family, tier and seed into a prompt, fixture, reference and verifier inputs. Training seeds start at 100,000. Development uses 10,000–99,999.
2. The [HTTP service](core/server.py) checks each reset and runs actions in disposable [offline Docker sandboxes](core/sandbox_pool.py). The verifier scores the final state and checks preservation. Healthy tasks require zero mutation.
3. The [data factory](data_factory/README.md) builds prompt manifests, supervised examples, anchors and [Harbor exports](data_factory/package_release_100.py). Raw teacher traces and evaluation caches stay outside Git.
4. The [trainer](trainer/) supports SFT cold starts, DAPO, CISPO, Dr.GRPO, GiGPO and Inkling-R3 routing replay. Install `.[train]` for the Python training dependencies. The [curriculum](trainer/curriculum.py) reserves one healthy group per batch and replaces rejected groups with the same kind of task.

The shell launchers are examples for dedicated training hosts. They require separate model files, a site-specific GPU scheduling guard and shared locks. They can stop and restore a configured service. Review the [architecture notes](docs/RL_SYSTEMS_ARCHITECTURE.md) before adapting them.

## Family catalogue

Each family supports **T1–T4**. The procedural sampler targets **20% healthy restraint**. The release includes two tasks per family. The tier columns count repairs in that release, with healthy tasks counted separately. Tracks follow the [release manifest](releases/omarchy-rl-100-v1/manifest.json), which groups `browser_memory_policy` under `sysops` even though its generator lives in `plugins_apps`.

| Track (families) | Generator IDs | T1 | T2 | T3 | T4 | Healthy |
|---|---|---:|---:|---:|---:|---:|
| `composed` (4) | `omarchy_dev_toolchain_cascade`, `omarchy_network_proxy_cascade`, `omarchy_session_boot_cascade`, `omarchy_theme_pipeline_cascade` | 0 | 1 | 3 | 2 | 2 |
| `desktop_dev` (8) | `audio_media_pipeline_gym`, `git_history_conflict_lab`, `i18n_packaging_build_gym`, `mise_declaration_optout`, `node_declaration_handoff`, `terminal_mux_profile_stack`, `tmux_pane_targeting`, `worktree_entry_contract` | 0 | 1 | 2 | 9 | 4 |
| `github_prs` (14) | `cli_compat_shim`, `cli_path_error_triage`, `cpu_allowlist_migration`, `editor_file_return`, `hw_guard_migration_lab`, `inline_code_shield`, `locale_availability_guard`, `optional_tool_migration`, `redacted_spotlight`, `scoped_process_env_isolation`, `sysfs_scoped_override`, `systemd_user_env_import`, `theme_key_fallback`, `theme_toml_consumer` | 0 | 5 | 14 | 4 | 5 |
| `plugins_apps` (9) | `chromium_feature_merge`, `ipc_daemon_protocol`, `ipc_handler_precedence`, `microphone_indicator_sync`, `proc_widget_telemetry`, `qml_reactive_component`, `restraint_triage_gym`, `theme_token_compiler`, `vault_stylesheet_sync` | 0 | 3 | 6 | 7 | 2 |
| `security_net` (4) | `backup_snapshot_integrity`, `container_compose_sandbox`, `nftables_firewall_policy`, `ssh_tls_hardening_stack` | 0 | 2 | 3 | 3 | 0 |
| `sysops` (11) | `browser_memory_policy`, `camera_access_wait`, `console_font_sizing`, `device_tree_compatibility`, `graphical_slice_budget`, `hypr_config_graph`, `pci_class_filter`, `shell_env_path_recovery`, `soundwire_enumeration_wait`, `systemd_service_mesh`, `xdg_mime_portal_stack` | 0 | 0 | 9 | 6 | 7 |
| **Total (50)** | **100 tasks** | **0** | **12** | **37** | **31** | **20** |

## Live calibration on the training release

The original run recorded 400 multi-turn model attempts with **0 infrastructure errors (0/400)**. Each model attempted every task once. The oracle row uses the reference solution. The [per-task scores](releases/omarchy-rl-100-v1/tasks_100_scores.csv) distinguish wrong repairs, unnecessary changes and truncations.

| Policy | Overall | Repairs (80) | Healthy (20) |
|---|---:|---:|---:|
| Oracle | 100% | 80 | 20 |
| Kimi K3.1 Pro | 69% | 58 | 11 |
| GLM-5.3 | 62% | 55 | 7 |
| DeepSeek-V4.1-Flash | 47% | 45 | 2 |
| GPT-OSS-120B | 19% | 0 | 19 |

The original family validation recorded **1,786/1,786 live Docker controls** across 34 existing families (958) and 16 additions (828). Separately, all 100 release tasks passed untouched, oracle and negative controls. See the [five-sheet catalogue](releases/omarchy-rl-100-v1/omarchy_rl_100_catalogue.xlsx) for the release audit. The original catalogue describes the full release bundle. This checkout omits trajectories and uses checksums for the included files only.

```bash
(cd releases/omarchy-rl-100-v1 && shasum -a 256 -c SHA256SUMS)
```

[Design history](wiki/README.md) · [MIT license](LICENSE)
