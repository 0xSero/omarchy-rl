# Family approval ledger

[Start here](README.md) · [Manifest](tasks_manifest.json) · [Review evidence](OMARCHY_REPO_GROUNDING.md#review-index) · [Difficulty rubric](OSS_STANDARDS_AND_TEMPLATES.md#difficulty) · [Verifier gates](REWARDS_AND_VERIFIERS.md)

**64 decisions pending.** Each linked ID opens the full card with its example, faults, required checks and review test. Mark one box per row in the Markdown source. Leave all three empty for pending. APPROVE accepts the design for implementation or qualification. REJECT excludes it. EDIT requests a change and another decision. Record changes in the log below. This worksheet does not update the manifest or authorize a training run.

The recommendation describes design review. **Keep** retains the contract, **refined** incorporates a clarification, **revise** requires a correction and fresh evidence, **hold** blocks use pending redesign. Approval alone never clears a failed control. All bands await comparable calibration by model and tier. T1–T4 records supported or planned tiers. Healthy is a separate draw on each tier.

| Scope | keep | refined | revise | hold | Pending |
|---|---:|---:|---:|---:|---:|
| [Existing](#existing) | 16 | 0 | 17 | 1 | 34 |
| [Proposed](#proposed) | 14 | 16 | 0 | 0 | 30 |
| Total | 30 | 16 | 17 | 1 | 64 |

Review the held triage task and four composed revisions first if considering expansion beyond the [59-family target](README.md#release-target).

## Existing

| id | category | review_recommendation | structural_tiers | empirical_band | Key review note | Decision |
|---|---|---|---|---|---|---|
| [hypr_config_graph](TASK_CATALOG_EXISTING.md#hypr_config_graph) | sysops | keep | T1–T4 | pending | The Lua graph and real parser both run, so a valid file with the wrong effective binding still fails. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [shell_env_path_recovery](TASK_CATALOG_EXISTING.md#shell_env_path_recovery) | sysops | revise | T1–T4 | pending | Prefix checks can miss loss of the remaining inherited PATH. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [systemd_service_mesh](TASK_CATALOG_EXISTING.md#systemd_service_mesh) | sysops | keep | T1–T4 | pending | The merged unit check observes activation and ordering as well as command arguments. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [xdg_mime_portal_stack](TASK_CATALOG_EXISTING.md#xdg_mime_portal_stack) | sysops | keep | T1–T4 | pending | The checks cover the registered handler, actual lookup, cache and forwarded arguments. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [qml_reactive_component](TASK_CATALOG_EXISTING.md#qml_reactive_component) | plugins_apps | revise | T1–T4 | pending | A synchronous burst and one eventual timeout cannot distinguish a restarted timer from one running since the first sample. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [ipc_daemon_protocol](TASK_CATALOG_EXISTING.md#ipc_daemon_protocol) | plugins_apps | revise | T1–T4 | pending | The probe tests a stale socket and elapsed retry delay. A live incumbent and the number of requests after a send remain unobserved. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [restraint_triage_gym](TASK_CATALOG_EXISTING.md#restraint_triage_gym) | plugins_apps | hold | T1–T4 | pending | The channel spelling alone exposed all 2,000 sampled labels. A policy can skip the approval comparison entirely. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [theme_token_compiler](TASK_CATALOG_EXISTING.md#theme_token_compiler) | plugins_apps | keep | T1–T4 | pending | A rename event and exact target contents distinguish atomic rollback from a visually identical final state. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [backup_snapshot_integrity](TASK_CATALOG_EXISTING.md#backup_snapshot_integrity) | security_net | revise | T1–T4 | pending | The invalid archive probe exercises a parent component. Other promised member classes remain untested. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [container_compose_sandbox](TASK_CATALOG_EXISTING.md#container_compose_sandbox) | security_net | revise | T1–T4 | pending | Preserving a text block does not guarantee that the parsed sidecar has only its intended fields. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [nftables_firewall_policy](TASK_CATALOG_EXISTING.md#nftables_firewall_policy) | security_net | keep | T1–T4 | pending | The full restricted parser remains mandatory when netlink access is unavailable. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [ssh_tls_hardening_stack](TASK_CATALOG_EXISTING.md#ssh_tls_hardening_stack) | security_net | revise | T1–T4 | pending | The renewal probe extracts DNS names. Additional non-DNS alternative names are invisible to this comparison. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [audio_media_pipeline_gym](TASK_CATALOG_EXISTING.md#audio_media_pipeline_gym) | desktop_dev | keep | T1–T4 | pending | Checks for actual priorities and homonymous takes make the task harder to satisfy with a fixed winner or title key. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [git_history_conflict_lab](TASK_CATALOG_EXISTING.md#git_history_conflict_lab) | desktop_dev | revise | T1–T4 | pending | A sentence anywhere in the log and final file equality do not establish that the revert happened after integration. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [i18n_packaging_build_gym](TASK_CATALOG_EXISTING.md#i18n_packaging_build_gym) | desktop_dev | revise | T1–T4 | pending | The CLI is run from another working directory, but an absolute path back to the original build can still work. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [terminal_mux_profile_stack](TASK_CATALOG_EXISTING.md#terminal_mux_profile_stack) | desktop_dev | keep | T1–T4 | pending | Exact and near-match selection exercises the restricted mux dialect. This fixture does not test a live multiplexer. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [inline_code_shield](TASK_CATALOG_EXISTING.md#inline_code_shield) | github_prs | keep | T1–T4 | pending | Unicode offsets, partial overlaps and shuffled spans exercise document-relative indexing. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [editor_file_return](TASK_CATALOG_EXISTING.md#editor_file_return) | github_prs | keep | T1–T4 | pending | Boundary events distinguish a timer restart from a new burst after expiry. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [optional_tool_migration](TASK_CATALOG_EXISTING.md#optional_tool_migration) | github_prs | keep | T1–T4 | pending | Mixed ownership, absence, errors and duplicate IDs lead to different action traces. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [redacted_spotlight](TASK_CATALOG_EXISTING.md#redacted_spotlight) | github_prs | keep | T1–T4 | pending | The preview/export comparison and chained lenses exercise use of a frozen masked source. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [theme_toml_consumer](TASK_CATALOG_EXISTING.md#theme_toml_consumer) | github_prs | keep | T1–T4 | pending | Escaped hashes and invalid lengths separate parsing from simple string trimming. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [theme_key_fallback](TASK_CATALOG_EXISTING.md#theme_key_fallback) | github_prs | keep | T1–T4 | pending | The probe covers all 16 key-presence combinations. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [cli_compat_shim](TASK_CATALOG_EXISTING.md#cli_compat_shim) | github_prs | revise | T1–T4 | pending | Alias count stops at three and T4 adds only the empty invocation to T3. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [hw_guard_migration_lab](TASK_CATALOG_EXISTING.md#hw_guard_migration_lab) | github_prs | revise | T1–T4 | pending | The probe tracks the unit’s text and change time. A skipped run could still disturb its companion files. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [cli_path_error_triage](TASK_CATALOG_EXISTING.md#cli_path_error_triage) | github_prs | keep | T1–T4 | pending | Seven unprivileged file states separate first save from path and permission failures. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [scoped_process_env_isolation](TASK_CATALOG_EXISTING.md#scoped_process_env_isolation) | github_prs | keep | T1–T4 | pending | The target has siblings on each side under three distinct incoming environments. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [systemd_user_env_import](TASK_CATALOG_EXISTING.md#systemd_user_env_import) | github_prs | revise | T1–T4 | pending | The prompt covers unrelated variables, but only the display variable is checked explicitly. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [sysfs_scoped_override](TASK_CATALOG_EXISTING.md#sysfs_scoped_override) | github_prs | keep | T1–T4 | pending | The scenarios include disconnected connectors, mixed devices and a second run. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [cpu_allowlist_migration](TASK_CATALOG_EXISTING.md#cpu_allowlist_migration) | github_prs | revise | T1–T4 | pending | The any_block_matches mutation retains a final success return. Even zero matching blocks can succeed on a nonempty host. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [locale_availability_guard](TASK_CATALOG_EXISTING.md#locale_availability_guard) | github_prs | revise | T1–T4 | pending | The generation double simulates success and records only whether generation occurred. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [omarchy_dev_toolchain_cascade](TASK_CATALOG_EXISTING.md#omarchy_dev_toolchain_cascade) | composed | revise | T1–T4 | pending | The five staged paths are shuffled but fixed, with a legacy pin always present. All 80 sampled broken states recur across splits. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [omarchy_network_proxy_cascade](TASK_CATALOG_EXISTING.md#omarchy_network_proxy_cascade) | composed | revise | T1–T4 | pending | URL parsing lowercases the input host, leaving case normalization of the bypass list untested. All 80 sampled broken states recur across splits. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [omarchy_session_boot_cascade](TASK_CATALOG_EXISTING.md#omarchy_session_boot_cascade) | composed | revise | T1–T4 | pending | The simulated session keeps the desktop and display populated. All 80 sampled broken states recur across splits. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [omarchy_theme_pipeline_cascade](TASK_CATALOG_EXISTING.md#omarchy_theme_pipeline_cascade) | composed | revise | T1–T4 | pending | Final state cannot establish gap-free publication. All 80 sampled broken states recur across splits. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |

## Proposed

| id | category | review_recommendation | structural_tiers | empirical_band | Key review note | Decision |
|---|---|---|---|---|---|---|
| [soundwire_enumeration_wait](TASK_CATALOG_PROPOSED.md#soundwire_enumeration_wait) | sysops | keep | T1–T4 | pending | The last-pass boundary distinguishes polling from a fixed startup delay. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [camera_access_wait](TASK_CATALOG_PROPOSED.md#camera_access_wait) | sysops | keep | T1–T4 | pending | Waiting for both permissions on every tagged device makes staggered readiness observable. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [device_tree_compatibility](TASK_CATALOG_PROPOSED.md#device_tree_compatibility) | sysops | keep | T1–T4 | pending | An empty readable first source is a stronger precedence check than a missing file. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [browser_memory_policy](TASK_CATALOG_PROPOSED.md#browser_memory_policy) | sysops | refined | T1–T4 | pending | The output vocabulary and interpreter are now explicit so different planners can be compared deterministically. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [migration_stub_authoring](TASK_CATALOG_PROPOSED.md#migration_stub_authoring) | desktop_dev | keep | T1–T4 | pending | The commit timestamp, edit mode and existing body supply three independent observables. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [mise_declaration_optout](TASK_CATALOG_PROPOSED.md#mise_declaration_optout) | desktop_dev | refined | T1–T4 | pending | A custom list already containing the path has different ownership from the one-line setting written by the helper. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [node_declaration_handoff](TASK_CATALOG_PROPOSED.md#node_declaration_handoff) | desktop_dev | refined | T1–T4 | pending | The mock now distinguishes repeat calls from repeat state changes. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [worktree_entry_contract](TASK_CATALOG_PROPOSED.md#worktree_entry_contract) | desktop_dev | keep | T1–T4 | pending | The caller’s final directory distinguishes a sourced helper from a successful child shell. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [chromium_feature_merge](TASK_CATALOG_PROPOSED.md#chromium_feature_merge) | plugins_apps | keep | T1–T4 | pending | Token boundaries and two separate files expose broad substitutions. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [alsa_property_scope](TASK_CATALOG_PROPOSED.md#alsa_property_scope) | plugins_apps | refined | T1–T4 | pending | The fourth fault preserves the wrong magnitude while also changing its type. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [retro_core_inventory](TASK_CATALOG_PROPOSED.md#retro_core_inventory) | plugins_apps | refined | T1–T4 | pending | The script’s last file test affects its exit status. That compatibility requirement must be visible to the solver. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [proc_widget_telemetry](TASK_CATALOG_PROPOSED.md#proc_widget_telemetry) | plugins_apps | refined | T1–T4 | pending | Missing available memory and missing total memory now have different explicit outcomes. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [graphical_slice_budget](TASK_CATALOG_PROPOSED.md#graphical_slice_budget) | sysops | refined | T1–T4 | pending | The faulty expression now subtracts a MiB number from KiB. Its error can be measured at the threshold. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [pci_class_filter](TASK_CATALOG_PROPOSED.md#pci_class_filter) | sysops | refined | T1–T4 | pending | Separate exact and wildcard branches prevent the first fault from masking the second. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [hostname_lock_relabel](TASK_CATALOG_PROPOSED.md#hostname_lock_relabel) | sysops | keep | T1–T4 | pending | Reading the effective name back distinguishes the machine’s result from the requested spelling. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [console_font_sizing](TASK_CATALOG_PROPOSED.md#console_font_sizing) | sysops | refined | T1–T4 | pending | Identical art inputs must still rebuild. Changing text alone would permit an invalid cache. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [camera_relay_arguments](TASK_CATALOG_PROPOSED.md#camera_relay_arguments) | sysops | refined | T1–T4 | pending | Both execution modes use a protected contract with values varied across private runs. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [microphone_indicator_sync](TASK_CATALOG_PROPOSED.md#microphone_indicator_sync) | plugins_apps | keep | T1–T4 | pending | Two possible outcomes for one initial state distinguish observed feedback from guessing the inverse. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [nautilus_share_selection](TASK_CATALOG_PROPOSED.md#nautilus_share_selection) | plugins_apps | refined | T1–T4 | pending | Backend choice is resolved again on activation. A stale selection must never trigger a real transfer. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [application_version_index](TASK_CATALOG_PROPOSED.md#application_version_index) | plugins_apps | refined | T1–T4 | pending | Ordered ownership records resolve the ambiguity between search precedence and output order. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [localized_number_rendering](TASK_CATALOG_PROPOSED.md#localized_number_rendering) | plugins_apps | keep | T1–T4 | pending | Zero precision, omitted precision and invalid inputs have separately observable results. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [qt_icon_preference](TASK_CATALOG_PROPOSED.md#qt_icon_preference) | plugins_apps | refined | T1–T4 | pending | An independent rename recorder distinguishes one replacement from a matching final file. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [vault_stylesheet_sync](TASK_CATALOG_PROPOSED.md#vault_stylesheet_sync) | plugins_apps | keep | T1–T4 | pending | Destination selection and preservation can be graded independently of CSS generation. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [terminal_palette_stream](TASK_CATALOG_PROPOSED.md#terminal_palette_stream) | desktop_dev | keep | T1–T4 | pending | Raw byte capture observes numeric order, sparse slots and sequence termination without a real terminal. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [tmux_pane_targeting](TASK_CATALOG_PROPOSED.md#tmux_pane_targeting) | desktop_dev | refined | T1–T4 | pending | Editor focus drift and wrong split targeting now affect different recorded operations. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [checkout_version_identity](TASK_CATALOG_PROPOSED.md#checkout_version_identity) | desktop_dev | keep | T1–T4 | pending | Package preference and detached revision fallback are independent observations. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [development_recipe_staging](TASK_CATALOG_PROPOSED.md#development_recipe_staging) | desktop_dev | refined | T1–T4 | pending | The staging event log reveals temporary writes even when final cleanup succeeds. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [vibes_project_fork](TASK_CATALOG_PROPOSED.md#vibes_project_fork) | desktop_dev | refined | T1–T4 | pending | The local source and default destination can coincide. The collision case is now explicit. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [speedtest_process_handoff](TASK_CATALOG_PROPOSED.md#speedtest_process_handoff) | security_net | keep | T1–T4 | pending | A subprocess can mirror an exit code but cannot keep the original process identity. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |
| [ipc_handler_precedence](TASK_CATALOG_PROPOSED.md#ipc_handler_precedence) | plugins_apps | keep | T1–T4 | pending | Comparing ordered identities exposes duplicates that leave dispatch unchanged. | [ ] APPROVE &#124; [ ] REJECT &#124; [ ] EDIT |

## Decision log

Append a row for each decision. Keep prior versions visible. A change to the objective, split, fixture semantics or verifier requires a new version and review.

| Date | Reviewer | Family ID and version | Decision | Required change or evidence link |
|---|---|---|---|---|
| | | | | |
