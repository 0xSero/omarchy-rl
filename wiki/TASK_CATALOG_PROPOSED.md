# Proposed tasks · 30 decisions

[Repository audit and exclusion method](OMARCHY_REPO_GROUNDING.md) · [Existing families](TASK_CATALOG_EXISTING.md) · [Machine-readable catalog](tasks_manifest.json)

All 30 are **drafts awaiting individual approval**. The IDs reserve a T4 example in the training namespace. Each prompt is newly written. No proposed generator, reference solver or executable episode exists yet. The category gives the suggested module location. All paths under /usr/share/omarchy are immutable references in the 4.6 image.

**Review outcome** · 14 keep and 16 refined after review. [Review index](OMARCHY_REPO_GROUNDING.md#review-index) · [First of the 18 additions](#graphical_slice_budget).

## How to read the cards

- Each **+** adds a fault to the preceding tier. Each fault must also fail in isolation on an otherwise correct reference. Only the stated repair files in a disposable project can change. Copy cases for verification after the agent stops. Keep expected traces, input variants and baseline snapshots outside the project. Mock commands, devices, clocks and service calls. Never operate on host settings. Publish the behavior contract, including compatibility quirks, in the fixture. The example symptom alone cannot specify every detail. Process exit codes and episode reward are distinct.
- Give healthy and broken draws the same symptom wording and decoys. Use the existing private 20% draw. Require matching task ID, family pass, preservation, intact vendor snapshot and no unwanted mutation. Healthy demands identical home and scratch snapshots including metadata. This applies even when a test would ordinarily create a cache. Evaluate with read-only inputs or in the verifier’s private copy.
- The **24 design checks** per card are 16 train/val × tier × health envelopes using the same draft prompt with design metadata represented as visible fixture text, plus eight separate text checks for the objective, state, four fault descriptions, verifier and exclusion rationale. They are repeated checks of a specification. The [pinned firewall](../core/firewall.py) cannot establish absence of semantic overlap in unseen fixtures. Each card also passed a separate name, target-hash and phrase review against available fingerprints.
- Before admission, rerun screening on every full instance, including final setup and private reference fields. Run broken starter, reference, isolated residual fault, healthy no-op, cosmetic edit and protected-file controls on the pinned CPU image. Measure prompt-only health AUC with held-out seeds. Approval of a design does not establish those results.

| Category | Count | Jump to a family |
|---|---:|---|
| sysops | 9 | [soundwire_enumeration_wait](#soundwire_enumeration_wait) · [camera_access_wait](#camera_access_wait) · [device_tree_compatibility](#device_tree_compatibility) · [browser_memory_policy](#browser_memory_policy) · [graphical_slice_budget](#graphical_slice_budget) · [pci_class_filter](#pci_class_filter) · [hostname_lock_relabel](#hostname_lock_relabel) · [console_font_sizing](#console_font_sizing) · [camera_relay_arguments](#camera_relay_arguments) |
| desktop_dev | 9 | [migration_stub_authoring](#migration_stub_authoring) · [mise_declaration_optout](#mise_declaration_optout) · [node_declaration_handoff](#node_declaration_handoff) · [worktree_entry_contract](#worktree_entry_contract) · [terminal_palette_stream](#terminal_palette_stream) · [tmux_pane_targeting](#tmux_pane_targeting) · [checkout_version_identity](#checkout_version_identity) · [development_recipe_staging](#development_recipe_staging) · [vibes_project_fork](#vibes_project_fork) |
| plugins_apps | 11 | [chromium_feature_merge](#chromium_feature_merge) · [alsa_property_scope](#alsa_property_scope) · [retro_core_inventory](#retro_core_inventory) · [proc_widget_telemetry](#proc_widget_telemetry) · [microphone_indicator_sync](#microphone_indicator_sync) · [nautilus_share_selection](#nautilus_share_selection) · [application_version_index](#application_version_index) · [localized_number_rendering](#localized_number_rendering) · [qt_icon_preference](#qt_icon_preference) · [vault_stylesheet_sync](#vault_stylesheet_sync) · [ipc_handler_precedence](#ipc_handler_precedence) |
| security_net | 1 | [speedtest_process_handoff](#speedtest_process_handoff) |

## soundwire_enumeration_wait

**task_id** `soundwire_enumeration_wait:t4:s100000` · **env_family** `soundwire_enumeration_wait` · **category** `sysops`  
**Source** `envs/sysops/soundwire_enumeration_wait.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-hw-wait-soundwire` · `/usr/share/omarchy/default/systemd/user/wireplumber.service.d/20-omarchy-soundwire.conf`

### Objective & Prompt Pattern

Bound WirePlumber startup delay while several SoundWire peripherals finish enumeration.

Draft T4 prompt for review

````text
Audio sometimes starts before all peripherals have numbers. Check the wait helper against the captured bus transitions. Keep login responsive on machines without that bus and leave a working helper alone.
````

### State & Fault Matrix

Repair `wait-sdw.sh`. Protected `bus.json` supplies successive sdw:* entries, driver presence, status and device_number. A fake sleep advances one frame. The service pre-start line is fixed.

| Case | Initial state |
|---|---|
| T1 | wait-sdw.sh treats Alert as unready. |
| T2 | + Accepts zero or malformed device_number. |
| T3 | + Stops after the first ready device. |
| T4 | + Sleeps after the last allowed pass. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Compare complete sleep trace and exit 0. No bus or no bound device means no delay. Every bound peripheral needs Attached or Alert and a positive decimal number. Re-read all after each tick until ready or N attempts. For N=1, 3 and 5, permanent waits take exactly N−1 delays at configured duration. No writes. A fixed delay fails.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.08264 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Only device enumeration and elapsed ticks. Excludes sink selection, speaker tuning migrations, volume balance and session condition changes.

### Individual review · KEEP

The last-pass boundary distinguishes polling from a fixed startup delay.

**Acceptance test** · Replay Alert, an unbound peripheral and one becoming ready on the last pass. Exhaustion takes N−1 delays.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## camera_access_wait

**task_id** `camera_access_wait:t4:s100000` · **env_family** `camera_access_wait` · **category** `sysops`  
**Source** `envs/sysops/camera_access_wait.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-hw-wait-camera-access` · `/usr/share/omarchy/default/systemd/user/wireplumber.service.d/10-omarchy-camera-access.conf`

### Objective & Prompt Pattern

Gate the camera pre-start delay on platform, media tags and actual read/write readiness.

Draft T4 prompt for review

````text
The conference camera can take a moment to become usable after sign-in. Replay the media inventory in this checkout and check the waiting logic. Avoid delays for unrelated devices. Change only a faulty helper. If the fixture already meets the contract, leave it unchanged.
````

### State & Fault Matrix

Repair `wait-media.sh`. Read-only `platform.txt`, `media.json` and `access.json` feed platform and udev doubles plus per-tick permissions. No real device nodes.

| Case | Initial state |
|---|---|
| T1 | wait-media.sh runs the probe on every platform. |
| T2 | + Uses substring matching instead of the :uaccess: tag. |
| T3 | + Accepts read or write alone. |
| T4 | + Stops as soon as one candidate is ready. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

On Qualcomm only, enumerate existing media* non-directories once, select the exact colon-delimited tag and await read AND write for all. Compare queried names, 0.1-second fake ticks and exit 0. No candidates means zero ticks. Permanent denial consumes exactly N ticks including the final one. Include delayed second device and false tag matches. No permission edits.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.04878 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Only the media access wait. No image tuning, capture geometry, login migration, device permission repair or session environment changes.

### Individual review · KEEP

Waiting for both permissions on every tagged device makes staggered readiness observable.

**Acceptance test** · Compare non-Qualcomm and false-tag cases with two qualifying devices. Exhaustion must include the final sleep.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## device_tree_compatibility

**task_id** `device_tree_compatibility:t4:s100000` · **env_family** `device_tree_compatibility` · **category** `sysops`  
**Source** `envs/sysops/device_tree_compatibility.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-hw-match-device-tree`

### Objective & Prompt Pattern

Resolve board compatibility from NUL-delimited firmware records without accidentally matching a related board.

Draft T4 prompt for review

````text
Our board detector recognizes a near match but sometimes misses the second identifier. Check the two firmware snapshots and the supplied board queries. Keep the fixtures unchanged and only repair the matcher if needed. If the fixture already meets the contract, leave it unchanged.
````

### State & Fault Matrix

Repair `match-board.sh`. Protected `proc/device-tree/compatible` and `sys/firmware/devicetree/base/compatible` are synthetic byte streams under non-root fixture paths.

| Case | Initial state |
|---|---|
| T1 | match-board.sh reads only the first NUL field. |
| T2 | + Treats case as significant. |
| T3 | + Interprets query characters as a glob. |
| T4 | + Combines both sources despite a readable first source. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Require silent status 0 iff any query equals a whole entry under C-locale case folding. Use first readable source, proc then sys, even if first is empty. Otherwise return 1, including no arguments. Test prefixes, literal stars, conflicting files and an absent source. Compare both streams unchanged. A substring matcher fails.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.07778 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · This is a binary record reader. It never evaluates processor allowlists, PCI drivers, display topology, device power or hardware provisioning actions.

### Individual review · KEEP

An empty readable first source is a stronger precedence check than a missing file.

**Acceptance test** · Combine a literal star, mixed case and a second NUL entry. An empty first file must shadow a matching second one.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## browser_memory_policy

**task_id** `browser_memory_policy:t4:s100000` · **env_family** `browser_memory_policy` · **category** `sysops`  
**Source** `envs/sysops/browser_memory_policy.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/install/helpers/browser-policy.sh` · `/usr/share/omarchy/default/chromium/policies/omarchy-low-memory.json`

### Objective & Prompt Pattern

Select a managed browser memory policy for a provisioned target without inheriting build-host RAM.

Draft T4 prompt for review

````text
The browser memory preset appears on some large machines and disappears on small ones. Check the provisioning rehearsal for installed systems and image builds. Preserve all unrelated policies and avoid edits if it already behaves correctly.
````

### State & Fault Matrix

Repair `plan-memory.sh` only. Protected `meminfo`, `image/target`, `memory-preset.json` and `managed/` model the target and current policy. Emit a plan without privileged operations.

| Case | Initial state |
|---|---|
| T1 | plan-memory.sh reads MemAvailable instead of MemTotal. |
| T2 | + Rejects the inclusive 9437184 KiB boundary. |
| T3 | + Treats zero or malformed data as low memory. |
| T4 | + Ignores the image-build marker and leaves stale managed policy. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Require exactly INSTALL or REMOVE plus newline on stdout and empty stderr. A trusted interpreter applies that single action to a fresh copy. Reject any other output before applying changes. INSTALL only for the first MemTotal field when it is a decimal integer in 1…9437184 KiB and there is no image marker. For INSTALL require managed/omarchy-low-memory.json exactly equal to memory-preset.json, mode 0644. Otherwise require REMOVE and absence, including a malformed first field followed by a valid one. Exercise ±1 around threshold, larger machine, missing input, marker and repeat. Exit 0, no other delta. Recommended-only placement fails.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.04178 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · This tests memory classification and policy placement. No default browser, link routing, command line launch, extension installation or browser environment repair.

### Individual review · REFINED

The output vocabulary and interpreter are now explicit so different planners can be compared deterministically.

**Acceptance test** · Place a malformed first total before a valid duplicate. Test marker presence, stale policy and an invalid action token.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## migration_stub_authoring

**task_id** `migration_stub_authoring:t4:s100001` · **env_family** `migration_stub_authoring` · **category** `desktop_dev`  
**Source** `envs/desktop_dev/migration_stub_authoring.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-dev-add-migration`

### Objective & Prompt Pattern

Create the correct migration stub from a checkout’s commit time while respecting unattended mode.

Draft T4 prompt for review

````text
Maintainers are getting inconsistent migration filenames between their editor and CI. Check the scaffold command using the bundled history and editor recorder. Keep existing migration bodies safe and leave a correct command alone.
````

### State & Fault Matrix

Repair `new-migration.sh`. Fixtures include `checkout/migrations/`, `history.json` with distinct author and committer epochs, and an editor recorder.

| Case | Initial state |
|---|---|
| T1 | new-migration.sh uses wall time. |
| T2 | + Uses caller directory despite the checkout override. |
| T3 | + Invokes the editor under --no-edit. |
| T4 | + Truncates an existing same-epoch migration and rejects legacy scopes. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Require migrations/<last committer epoch>.sh under the override or current checkout, exact absolute path plus newline on stdout, empty new file or unchanged existing bytes. Record one nvim call with relative path unless suppressed. Each legacy user/system argument produces a warning and no scoped directory. Help succeeds and unknown flag returns 1 without edits. Repeat with spaces and collision. A new timestamp per invocation fails.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.04138 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Only authoring a new file. No running migration batches, login repair, notification processing, unit ownership, rollback or package transaction.

### Individual review · KEEP

The commit timestamp, edit mode and existing body supply three independent observables.

**Acceptance test** · Make author, committer and current time differ. Repeat the same epoch with --no-edit and require no editor call.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## mise_declaration_optout

**task_id** `mise_declaration_optout:t4:s100000` · **env_family** `mise_declaration_optout` · **category** `desktop_dev`  
**Source** `envs/desktop_dev/mise_declaration_optout.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-mise-default-tools`

### Objective & Prompt Pattern

Respect a user’s choice to disable and re-enable system mise declarations without replacing their settings.

Draft T4 prompt for review

````text
After I switch the distribution tools off and on, my own mise settings sometimes disappear. Check listing, lookup and both transitions using the local shim recorder. Keep any custom ignore list intact. Leave working files alone.
````

### State & Fault Matrix

Repair `default-tools.sh`. `conf.d/omarchy-tools.toml` and `home/.config/mise/miserc.toml` are private-case inputs. The reshim double records invocations.

| Case | Initial state |
|---|---|
| T1 | default-tools.sh includes keys outside [tools]. |
| T2 | + Declares ignores an active opt-out or counts a commented one. |
| T3 | + Disable appends a duplicate ignored_config_paths key. |
| T4 | + Enable deletes custom lists or reverses reshim order. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

List tool names in file order including quoted names. Exact declares status 0 only for active names. Disable appends one canonical ignored path with newline handling, then user reshim. Disable with an unrelated list fails unchanged. If a custom list already contains the path, leave it unchanged and run user reshim. Ignore full-line comments. Enable removes only the owned line, normalizes trailing newlines to one after removal, deletes an otherwise whitespace-only file, runs system then user reshim. Still opted out means failure and no reshim. Compare bytes and call order on repeats. Blind regeneration fails.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.05957 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Only declaration visibility and explicit opt-out ownership. No project version resolution, PATH recovery, agent defaults or installation.

### Individual review · REFINED

A custom list already containing the path has different ownership from the one-line setting written by the helper.

**Acceptance test** · Test both user lists, comments and trailing blank lines. Record system and user reshim order independently.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## node_declaration_handoff

**task_id** `node_declaration_handoff:t4:s100000` · **env_family** `node_declaration_handoff` · **category** `desktop_dev`  
**Source** `envs/desktop_dev/node_declaration_handoff.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/migrations/1792343099.sh`

### Objective & Prompt Pattern

Retire an obsolete global Node latest pin only once the system declaration is active.

Draft T4 prompt for review

````text
Several upgraded profiles now get a second Node declaration. Rehearse the transition on the supplied profiles. Keep deliberate versions and installed runtimes. Only change the migration if the replay shows a problem. If the fixture already meets the contract, leave it unchanged.
````

### State & Fault Matrix

Repair `retire-node.sh`. Protected fixtures `declarations.json`, `global.toml`, `project.toml` and `runtimes.json` feed fake declares and unuse commands. Only the simulated global latest declaration may disappear.

| Case | Initial state |
|---|---|
| T1 | retire-node.sh queries a different tool. |
| T2 | + Runs cleanup when declares returns false. |
| T3 | + Removes all versions instead of node@latest. |
| T4 | + Omits --no-prune or selects the project scope. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

The trace starts with declares node. Only a true result permits exactly mise unuse -g --no-prune node@latest. Run twice with active, absent and opted-out declarations, latest, explicit version and no global entry. Compare final bytes and runtime inventory. Require one cleanup per eligible invocation and none otherwise. An absent latest pin is a successful mock no-op. A cleanup error must propagate with no other actions. Unconditional removal fails.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.06818 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · This tests one version-specific retirement with an existing declaration provider. No optional package-manager install queue, package removal, update sequence or editing the provider itself.

### Individual review · REFINED

The mock now distinguishes repeat calls from repeat state changes.

**Acceptance test** · Repeat on active and opted-out profiles with and without a latest pin. Preserve explicit versions and installed runtimes.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## worktree_entry_contract

**task_id** `worktree_entry_contract:t4:s100000` · **env_family** `worktree_entry_contract` · **category** `desktop_dev`  
**Source** `envs/desktop_dev/worktree_entry_contract.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/default/bash/fns/worktrees`

### Objective & Prompt Pattern

Keep branch identity, checkout path and shell location consistent when creating a sibling worktree.

Draft T4 prompt for review

````text
Opening a new topic with a slash in its name sometimes leaves my terminal in the wrong project. Rehearse creation from a directory with spaces. Verify what happens when creation fails and leave the helper alone if sound.
````

### State & Fault Matrix

Repair only the `ga` function in `topic.sh`. A protected shell harness sources it, records git and mise argv and observes the final directory. The checkout double creates an empty sibling on success.

| Case | Initial state |
|---|---|
| T1 | topic.sh changes the actual branch name to the path slug. |
| T2 | + Replaces only the first slash in the directory slug. |
| T3 | + Splits a spaced repository path. |
| T4 | + Continues to trust or cd after failed creation. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

For nonempty branch B, require git worktree add -b B ../<base>--<B with every slash replaced by hyphen>, then mise trust on that single relative path and final cwd inside it. Missing argument yields usage and 1. Failed add yields 1, no trust and original cwd. Compare ordered argv and tree, including nested branches. Spawning a subshell that loses cd fails.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.07143 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Only create-and-enter behavior. No history merge, Git profile/include edits, worktree removal or developer symlink cleanup.

### Individual review · KEEP

The caller’s final directory distinguishes a sourced helper from a successful child shell.

**Acceptance test** · Use feature/a/b in a spaced repository and verify no trust or directory change after failed creation.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## chromium_feature_merge

**task_id** `chromium_feature_merge:t4:s100001` · **env_family** `chromium_feature_merge` · **category** `plugins_apps`  
**Source** `envs/plugins_apps/chromium_feature_merge.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-chromium-add-feature` · `/usr/share/omarchy/config/chromium-flags.conf` · `/usr/share/omarchy/config/chrome-flags.conf`

### Objective & Prompt Pattern

Merge an individual Chromium feature switch into two independently maintained flag files.

Draft T4 prompt for review

````text
I keep different startup flags for Chrome and Chromium. Check whether adding one feature preserves my other switches, trial parameters and comments on both runs. Repair the helper only if the fixtures show damage. If the fixture already meets the contract, leave it unchanged.
````

### State & Fault Matrix

Repair `add-feature.sh`. Private copies of `.config/chromium-flags.conf` and `.config/chrome-flags.conf` vary independently. Use at most one active enable-features token per file.

| Case | Initial state |
|---|---|
| T1 | add-feature.sh treats a longer name as an exact match. |
| T2 | + Counts commented switches or misses a feature with : or < suffix. |
| T3 | + Appends after a trailing comment or neighboring switch. |
| T4 | + Creates absent files or breaks a symlink during replay. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Reject non-alphanumeric or empty names with exit 1 and no delta. For valid inputs compare both files byte-for-byte to a token-aware oracle. Extend the active list exactly once before adjacent text, handle empty lists or missing final newline, never create a missing file, preserve symlink identity and all comments. Run twice and require identical second state. Fixing only the first file fails.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.04520 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Only feature-list tokenization. No copy-URL shortcut, native host, environment, webapp identity, MIME defaults or desktop-entry arguments.

### Individual review · KEEP

Token boundaries and two separate files expose broad substitutions.

**Acceptance test** · Include shared symlink targets, commented-only features and existing parameterized names. Require zero second-run writes.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## alsa_property_scope

**task_id** `alsa_property_scope:t4:s100000` · **env_family** `alsa_property_scope` · **category** `plugins_apps`  
**Source** `envs/plugins_apps/alsa_property_scope.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/default/wireplumber/wireplumber.conf.d/alsa-soft-mixer.conf` · `/usr/share/omarchy/config/wireplumber/wireplumber.conf.d/kef-lsx-no-suspend.conf`

### Objective & Prompt Pattern

Separate card-level software mixing from a device-specific output suspend exception.

Draft T4 prompt for review

````text
A USB speaker still falls asleep and another device picked up its exception. Inspect the two audio rules with the recorded objects. Preserve unrelated properties and avoid writing if the rules already match.
````

### State & Fault Matrix

Repair `rules/alsa-soft-mixer.conf` (A) and `rules/kef-lsx-no-suspend.conf` (K). Protected `objects.json` provides cards, nodes and existing property sets. Use the fixture’s restricted SPA-JSON grammar.

| Case | Initial state |
|---|---|
| T1 | K sets suspend timeout to integer 5. |
| T2 | + K widens its match to all USB outputs. |
| T3 | + A targets node.name instead of device.name. |
| T4 | + A uses a string instead of boolean and K changes integer 5 to string "5". |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Use literal prefixes for the restricted fixture model, including punctuation. Parse both monitor.alsa.rules arrays and evaluate matches in a private interpreter. Require boolean api.alsa.soft-mixer=true only on alsa_card devices and integer session.suspend-timeout-seconds=0 only on alsa_output.usb-KEF_LSX_II_LT prefixed nodes. Compare complete typed maps including near-miss models, inputs, unrelated properties and repeat application. A blanket rule fails.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.11494 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Only ALSA object properties. No sink ranking, cue generation, Bluetooth, speaker tuning migration or volume balance.

### Individual review · REFINED

The fourth fault preserves the wrong magnitude while also changing its type.

**Acceptance test** · Test a near-match model and separately reject boolean false, numeric five and string zero for the timeout.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## retro_core_inventory

**task_id** `retro_core_inventory:t4:s100000` · **env_family** `retro_core_inventory` · **category** `plugins_apps`  
**Source** `envs/plugins_apps/retro_core_inventory.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-games-retro-cores`

### Objective & Prompt Pattern

Report installed preferred RetroArch cores with stable labels and ordering.

Draft T4 prompt for review

````text
The retro tools list includes entries I cannot use and changes order between machines. Compare the inventory helper with the supplied preference table and fake library directory. Keep the table unchanged and skip edits when correct. Keep the documented exit behavior. With a library directory present, return 0 if the last preferred core is installed and 1 otherwise. A missing directory returns 0.
````

### State & Fault Matrix

Repair `list-cores.sh`. Read-only `preferred.tsv` models the ordered label/slug pairs. `libretro/` contains inert files and directories only.

| Case | Initial state |
|---|---|
| T1 | list-cores.sh tests a shortened suffix. |
| T2 | + Treats matching directories as installed libraries. |
| T3 | + Uses directory order and includes unlisted cores. |
| T4 | + Splits multiword labels or drops underscore-containing slugs. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Require stdout to equal the ordered concatenation of `label (slug)` plus newline for each preferred slug with a regular `{slug}_libretro.so`. Missing directory gives empty output and status 0. For a present directory use the upstream final test status, 0 when last preferred core is present and 1 when absent. Check sparse, empty, complete, lookalike and shuffled sets with empty stderr and no writes. Sorting alphabetically fails.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.04762 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Only file inventory and formatting. No gameplay, emulation, ROM content, launcher search, package inventory or installation.

### Individual review · REFINED

The script’s last file test affects its exit status. That compatibility requirement must be visible to the solver.

**Acceptance test** · Keep all earlier cores identical and toggle only the final library. Verify both stdout and exit status.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## proc_widget_telemetry

**task_id** `proc_widget_telemetry:t4:s100001` · **env_family** `proc_widget_telemetry` · **category** `plugins_apps`  
**Source** `envs/plugins_apps/proc_widget_telemetry.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-system-stats`

### Objective & Prompt Pattern

Convert proc snapshots into the exact numeric stream consumed by the system statistics widget.

Draft T4 prompt for review

````text
The monitor widget changes its memory reading with my language settings. Check the widget output against the recorded system snapshots, including a sample with missing memory totals. Leave a correct formatter alone.
````

### State & Fault Matrix

Repair `widget-stats.sh` in --bar-widget mode. Frozen `proc/stat`, `proc/meminfo` and `proc/loadavg` provide observations. No host counters are read.

| Case | Initial state |
|---|---|
| T1 | widget-stats.sh uses MemFree instead of MemAvailable. |
| T2 | + Adds per-core rows to aggregate counters. |
| T3 | + Uses locale decimal separators or wrong precision. |
| T4 | + Emits a spurious memory row for zero totals or drops load when memory is missing. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Require exit 0 and exact newline-terminated TSV in CPU, memory, load order. CPU row uses lowercase cpu, the aggregate idle field and sum of all numeric fields on row one. Memory row uses lowercase memory and 100 × (total − available) / total using C-locale awk %.2f only if total > 0. Treat missing available as zero and omit memory if total is absent. Load row uses lowercase load and the first load token if present. Compare independent missing-field and multicore cases. A plausible percentage with the wrong denominator fails.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.04000 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Only raw proc arithmetic and TSV. No bar layout, tray state, processor allowlist, model usage or power policy.

### Individual review · REFINED

Missing available memory and missing total memory now have different explicit outcomes.

**Acceptance test** · Probe multicore rows, absent load, missing available and missing total under a non-C locale. Compare the exact TSV.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## graphical_slice_budget

**task_id** `graphical_slice_budget:t4:s100000` · **env_family** `graphical_slice_budget` · **category** `sysops`  
**Source** `envs/sysops/graphical_slice_budget.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-apply-high-memory`

### Objective & Prompt Pattern

Calculate a graphical slice limit from installed RAM and publish the drop-in atomically.

Draft T4 prompt for review

````text
Check the memory limit installer on the machine snapshots. Our larger desktops need space left for the system. Keep lower-memory machines and existing user overrides untouched. If the fixture already meets the contract, leave it unchanged.
````

### State & Fault Matrix

Repair `slice-limit.sh`. A private root contains `meminfo` and `app-graphical.slice.d/`. A publication recorder observes file modes and renames.

| Case | Initial state |
|---|---|
| T1 | Reads MemAvailable instead of the first MemTotal. |
| T2 | + Excludes exactly 58720256 KiB. |
| T3 | + Computes floor((KiB − 11264) / 1024), mixing MiB and KiB. |
| T4 | + Overwrites the destination in place and leaves an extra temporary file. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Reject extra args with status 2. Missing, malformed or subthreshold first total means 0 and zero changes. Otherwise require 10-omarchy-high-memory.conf with exactly [Slice] and MemoryMax=<floor(KiB/1024)−11264>M on separate newline-terminated lines, mode 0644. Require a single rename into place, no residue and unchanged sibling bytes.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.05263 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Runtime memory arithmetic only. Excludes browser policy, persistent unit ownership and processor tuning.

### Individual review · REFINED

The faulty expression now subtracts a MiB number from KiB. Its error can be measured at the threshold.

**Acceptance test** · Check below, at and above threshold with nonintegral MiB totals. Keep the old descriptor open and verify its original bytes after replacement. At 58720256 KiB expect MemoryMax=46080M.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## pci_class_filter

**task_id** `pci_class_filter:t4:s100001` · **env_family** `pci_class_filter` · **category** `sysops`  
**Source** `envs/sysops/pci_class_filter.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-hw-pci`

### Objective & Prompt Pattern

Match PCI vendor and device IDs with an optional class-prefix list across a synthetic inventory.

Draft T4 prompt for review

````text
Our setup check chooses the wrong peripheral when two devices share a vendor. Check class filtering and exact IDs against the fixture directories. Preserve the inventory. If the fixture already meets the contract, leave it unchanged.
````

### State & Fault Matrix

Repair `match-pci.sh`. Each synthetic device folder contains `vendor`, `device` and optionally `class`. Only unrelated peripheral types are modeled. Use match-pci.sh [--class PREFIX,...] TARGET... with hexadecimal IDs or vendor:*. Malformed targets count as nonmatches.

| Case | Initial state |
|---|---|
| T1 | For exact vendor:device pairs, compares only vendor. Wildcards use a separate branch. |
| T2 | + The separate wildcard branch treats vendor:* as a literal device instead of matching any device for that vendor. |
| T3 | + Tests only the first class prefix and requires an exact class. |
| T4 | + Combines a class from one device with IDs from a different one. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Require silent status 2 for missing targets or missing class argument, 0 for any single eligible device, 1 otherwise. Lowercase hex, remove device-file 0x prefixes, accept comma-separated class prefixes with optional 0x. Skip unreadable ID fields and require readable class only when filtering. Compare source tree unchanged.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.06481 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Bus inventory only. No driver binding, connector, processor profile, power setting or display policy.

### Individual review · REFINED

Separate exact and wildcard branches prevent the first fault from masking the second.

**Acceptance test** · Pair two devices where neither qualifies alone, then change just one class to meet the second prefix. Include uppercase hex and an absent class. Isolate exact-only and wildcard-only queries.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## hostname_lock_relabel

**task_id** `hostname_lock_relabel:t4:s100001` · **env_family** `hostname_lock_relabel` · **category** `sysops`  
**Source** `envs/sysops/hostname_lock_relabel.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-setup-hostname`

### Objective & Prompt Pattern

Update application lock symlinks after a simulated hostname change without disturbing other owners.

Draft T4 prompt for review

````text
Some desktop apps still think their profile belongs to the old machine. Rehearse a rename with the fake system service and check which lock links follow it. Leave foreign locks as they are. If the fixture already meets the contract, leave it unchanged.
````

### State & Fault Matrix

Repair `rename-host.sh`. Protected `rename-cases.json` supplies old, requested and effective names. `lock-profiles/` models application folders. No hostname change occurs outside the mock. Use nonempty explicit input only. Readback failure returns nonzero before touching any link.

| Case | Initial state |
|---|---|
| T1 | Accepts leading hyphens or labels longer than 63 characters. |
| T2 | + Uses requested name instead of reading back the effective name. |
| T3 | + Scans only one directory level. |
| T4 | + Rewrites other owners or loses the numeric PID suffix. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

For explicit nonempty names allow only 1–63 ASCII letters, digits or interior hyphens. Invalid input returns 1 without a call. On success require one rename and a fresh name read. Replace only SingletonLock symlinks one or two directories below config whose whole target is old-name followed by a hyphen and decimal digits. Preserve digits including zeros. Compare complete tree, regular files, nonmatching links and depth-three entries.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.04545 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Only synthetic hostname propagation. No live sessions, credentials, profile launch or desktop entry edits.

### Individual review · KEEP

Reading the effective name back distinguishes the machine’s result from the requested spelling.

**Acceptance test** · Use an effective name differing from the request and a hyphenated old name. Simulate a failed rename and require failure with zero relabels.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## console_font_sizing

**task_id** `console_font_sizing:t4:s100000` · **env_family** `console_font_sizing` · **category** `sysops`  
**Source** `envs/sysops/console_font_sizing.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/install/provisioning/console-font.sh`

### Objective & Prompt Pattern

Choose a stable installer console font and rebuild personalized glyphs only when required.

Draft T4 prompt for review

````text
Setup text keeps changing size when the form redraws. Check the console font selector with the recorded terminal geometry. Reuse plain fonts when possible and keep the optional art current. If the fixture already meets the contract, leave it unchanged.
````

### State & Fault Matrix

Repair `select-console.sh`. `geometry.tsv` supplies rows, columns and current cell dimensions. Stub builders and a setfont recorder operate on a private cache.

| Case | Initial state |
|---|---|
| T1 | Compares raw row and column counts. |
| T2 | + Rounds after combining dimensions instead of truncating each axis separately. |
| T3 | + Treats an empty cached font as reusable. |
| T4 | + Reuses the art font after the accompanying text changes. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Require ter-v32b when 4 × floor(cols × width / 16) × floor(rows × height / 32) ≥ 22000, otherwise ter-v16b. Reuse a nonempty plain PSF, always rebuild the -art PSF with ordered inputs. Bind exactly the selected output to the supplied virtual tty. Invalid geometry or failed build returns 1 with no setfont call.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.07937 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Installer geometry and cache behavior only. Excludes desktop font selection, display scaling and terminal rendering settings.

### Individual review · REFINED

Identical art inputs must still rebuild. Changing text alone would permit an invalid cache.

**Acceptance test** · Re-express the same physical size under both cell sizes. Include a threshold crossing, empty cache and a second art request with different text. Repeat identical art twice for two builds, and uncached plain twice for one.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## camera_relay_arguments

**task_id** `camera_relay_arguments:t4:s100000` · **env_family** `camera_relay_arguments` · **category** `sysops`  
**Source** `envs/sysops/camera_relay_arguments.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-camera-relay`

### Objective & Prompt Pattern

Assemble the camera relay pipeline with the right per-user calibration search order.

Draft T4 prompt for review

````text
The relay starts but ignores my local calibration. Compare both startup modes against the supplied launch recorder. Keep paths with spaces intact and leave the device recordings alone.
````

### State & Fault Matrix

Repair `relay-args.sh` after device selection. Protected `relay.json` supplies dimensions, options and selected node. `ipa-dirs.json` models user and packaged calibration folders. No device opens. Protected `relay-format.txt` supplies both exact templates and the environment schema.

| Case | Initial state |
|---|---|
| T1 | Searches packaged calibration first. |
| T2 | + Adds missing directories or a trailing empty search component. |
| T3 | + Splits the input pipeline across arguments or drops a zero-valued tuning option. |
| T4 | + Uses the override executable in native mode or forgets the selected node in its environment. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

With initially unset search path, export LIBCAMERA_IPA_CONFIG_PATH with only existing directories in user then packaged order joined by colon, unset if neither. For override mode compare exact four arguments -i, input pipeline, -o, output pipeline per the supplied format and options in camera-name, gamma, contrast, saturation order. For native mode compare daemon, empty argv tail, device and all named environment values. Require one invocation and propagate its status. Input uses libcamerasrc with camera-name then nonempty options, raw width and height, then videoconvert n-threads=4. Output uses appsrc raw format, width, height and framerate, videoconvert then v4l2sink with selected path. Native exports OMARCHY_CAMERA_DEVICE, CAMERA_NAME, WIDTH, HEIGHT, FORMAT, FRAMERATE, BASE_GAMMA, GAMMA, CONTRAST, SATURATION, BRIGHTNESS, WARMTH and TINT. Use complete input records. Empty options are omitted only from the override pipeline.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.05469 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Only post-selection launch arguments. No camera access waits, sensor tuning edits, geometry selection or media capture.

### Individual review · REFINED

Both execution modes use a protected contract with values varied across private runs.

**Acceptance test** · Use a path containing spaces, gamma zero and absent contrast. Run native and override with identical dimensions and force the recorder to exit 7. Vary the selected node and frame rate on a second run.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## microphone_indicator_sync

**task_id** `microphone_indicator_sync:t4:s100000` · **env_family** `microphone_indicator_sync` · **category** `plugins_apps`  
**Source** `envs/plugins_apps/microphone_indicator_sync.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-audio-input-mute`

### Objective & Prompt Pattern

Synchronize the microphone mute indicator and on-screen feedback with the observed post-toggle state.

Draft T4 prompt for review

````text
The microphone light and the on-screen symbol sometimes disagree. Replay the bundled source responses, including an unplugged microphone. Only repair the feedback helper if the trace is wrong. If the fixture already meets the contract, leave it unchanged.
````

### State & Fault Matrix

Repair `mic-feedback.sh`. `responses.json` drives read, toggle, LED, translation and OSD recorders. All calls are simulated.

| Case | Initial state |
|---|---|
| T1 | Reads the output device instead of the default input. |
| T2 | + Toggles despite a missing source. |
| T3 | + Derives the indicator from the initial state. |
| T4 | + Swaps the muted and active translation or icon. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Require initial get-volume on @DEFAULT_AUDIO_SOURCE@. Without a `Volume:` line at column one require only microphone-off feedback using audio.noMicrophone, one diagnostic and status 1. Otherwise require one toggle and a second read, then LED on, microphone-muted and audio.micMuted for MUTED, else LED off, microphone and audio.micOn. Require status 0 and ordered trace.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.10127 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Input mute feedback only. Excludes sink selection, output balance, notification delivery and Bluetooth.

### Individual review · KEEP

Two possible outcomes for one initial state distinguish observed feedback from guessing the inverse.

**Acceptance test** · Replay the same initial read with opposite second responses and with unchanged mute state. A guessed inversion must fail. A leading-space Volume: decoy must cause no toggle or LED call.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## nautilus_share_selection

**task_id** `nautilus_share_selection:t4:s100000` · **env_family** `nautilus_share_selection` · **category** `plugins_apps`  
**Source** `envs/plugins_apps/nautilus_share_selection.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/default/nautilus-python/extensions/localsend.py`

### Objective & Prompt Pattern

Preserve ordered local paths when a Nautilus extension hands a selection to a native or Flatpak application.

Draft T4 prompt for review

````text
The file manager’s share action sometimes drops files or offers itself when nothing can be sent. Verify the extension against the mock file list and both installation types. Do not send anything. If the fixture already meets the contract, leave it unchanged.
````

### State & Fault Matrix

Repair `share-action.py`. Read-only `selection.json` and `programs.json` feed fake file objects, lookup and a subprocess recorder. No transport exists.

| Case | Initial state |
|---|---|
| T1 | Treats remote or pathless selections as local. |
| T2 | + Sorts paths and loses first-seen ordering. |
| T3 | + Prefers Flatpak over a native installation. |
| T4 | + Omits the closing Flatpak forwarding delimiter or starts a send during menu construction. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Require one menu item only with at least one local path and available backend. Keep first occurrence of every nonempty path. Include local directories. Require Send via LocalSend for one path and Send selected via LocalSend for more. Resolve the backend again on activation. If both have disappeared, return without sending. No send before activation. Native receives --headless send and separate paths. Otherwise require successful Flatpak info and run --file-forwarding org.localsend.localsend_app with paths between two @@ tokens. No backend gives no item.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.05172 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Only file-manager selection and mock argv. No external sharing, desktop launcher or local media queue processing.

### Individual review · REFINED

Backend choice is resolved again on activation. A stale selection must never trigger a real transfer.

**Acceptance test** · Use duplicates, a remote object, a directory and a spaced name. Change backend availability between menu creation and activation and recheck dispatch.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## application_version_index

**task_id** `application_version_index:t4:s100000` · **env_family** `application_version_index` · **category** `plugins_apps`  
**Source** `envs/plugins_apps/application_version_index.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-launch-versions`

### Objective & Prompt Pattern

Join desktop file identities to package ownership records and normalize display versions.

Draft T4 prompt for review

````text
The About view lists duplicate applications and package revisions. Check the version index against the recorded file owners, including nested application directories. Preserve the entries and only edit the indexer if it misreports a version.
````

### State & Fault Matrix

Repair `app-versions.sh`. Protected `data-roots.json` and `owners.txt` simulate XDG search roots and ordered package ownership responses.

| Case | Initial state |
|---|---|
| T1 | Uses only the basename for nested desktop IDs. |
| T2 | + Reads system roots before the user root. |
| T3 | + Lets an unowned file suppress a later owned duplicate. |
| T4 | + Leaves package epoch or final release suffix in version output. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Walk user then configured system application roots and sort paths within each. Require the ownership query to follow that complete root and path order. The mock returns records in query order. Strip .desktop and replace relative slashes by hyphens. Emit first owned record per ID as ID, tab, version, newline in ownership order. Remove epoch through first colon and only the last hyphen suffix. Ignore ownership noise. Empty inventory gives empty stdout and no query. No edits.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.04000 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Read-only version display. Excludes entry launch, search, visibility, arguments, synchronization and package installation.

### Individual review · REFINED

Ordered ownership records resolve the ambiguity between search precedence and output order.

**Acceptance test** · Test nested and flat names mapping to one ID with a missing first owner, a spaced path and a version containing an internal hyphen. Repeat with both duplicates owned at distinct versions.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## localized_number_rendering

**task_id** `localized_number_rendering:t4:s100000` · **env_family** `localized_number_rendering` · **category** `plugins_apps`  
**Source** `envs/plugins_apps/localized_number_rendering.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/shell/Commons/Numbers.js`

### Objective & Prompt Pattern

Format numeric widget values using a supplied decimal separator and digit alphabet.

Draft T4 prompt for review

````text
The widget translates the label but some digits stay in the wrong script. Check its number formatter with the supplied locale table and invalid readings. Preserve the original precision choices. If the fixture already meets the contract, leave it unchanged.
````

### State & Fault Matrix

Repair `number-view.js`. `formats.json` holds decimal marks, optional precision and the zero digit. The test runner calls the pure formatter without Qt.

| Case | Initial state |
|---|---|
| T1 | Treats precision zero as absent. |
| T2 | + Uses fixed decimals when precision is omitted. |
| T3 | + Replaces only the first ASCII digit. |
| T4 | + Coerces non-finite readings to zero or applies localization to them. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

For finite numeric conversion require JavaScript String(number) when precision is absent and toFixed(precision) otherwise. Replace the decimal point by the requested nonempty separator and map every ASCII digit by its offset from the specified BMP zero. Nonfinite input returns its original string. Compare exact ordered Unicode strings including negatives and trailing zeros, no grouping or mutation.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.08537 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Formatting only. No locale installation, plural compiler, translation bundle or regional preference command.

### Individual review · KEEP

Zero precision, omitted precision and invalid inputs have separately observable results.

**Acceptance test** · Compare omitted precision with zero on the same negative fractional input. Include repeated digits, two zero alphabets and an unparseable string containing digits.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## qt_icon_preference

**task_id** `qt_icon_preference:t4:s100000` · **env_family** `qt_icon_preference` · **category** `plugins_apps`  
**Source** `envs/plugins_apps/qt_icon_preference.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-theme-set-qt`

### Objective & Prompt Pattern

Preserve a symlinked Qt configuration while applying a single icon preference.

Draft T4 prompt for review

````text
Every refresh seems to disturb my linked Qt settings. Rehearse the icon preference change on regular and linked copies. Keep unrelated keys and avoid rewriting a correct preference.
````

### State & Fault Matrix

Repair `qt-preference.sh`. Private `qtengine/config.json` may be absent, regular or linked to an in-fixture file. The desired iconTheme is Adwaita.

| Case | Initial state |
|---|---|
| T1 | Creates a missing config. |
| T2 | + Replaces the whole theme object. |
| T3 | + Replaces the link instead of its target. |
| T4 | + Rewrites matching settings or leaves temporary output on invalid JSON. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

All statuses below are process exits. Missing or already correct gives 0 and no metadata delta. Otherwise require exactly theme.iconTheme changed to Adwaita, all other JSON equal, same link text and one replacement of the resolved target. Model the packaged jq empty-input behavior separately. An empty regular file stays empty after one replacement and exits 0. For nonempty files with malformed syntax the command returns 1 with original bytes and no residue. Count renames with a recorder outside the agent tree. Repeat successful nonempty cases with zero further writes.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.06667 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · One application setting only. No icon color rendering, legacy palette import, symlink farm or template installation.

### Individual review · REFINED

An independent rename recorder distinguishes one replacement from a matching final file.

**Acceptance test** · Use two symlinks pointing to one target with custom nested settings. Assert identity of both links and preserve malformed input on failure.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## vault_stylesheet_sync

**task_id** `vault_stylesheet_sync:t4:s100001` · **env_family** `vault_stylesheet_sync` · **category** `plugins_apps`  
**Source** `envs/plugins_apps/vault_stylesheet_sync.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-theme-set-obsidian`

### Objective & Prompt Pattern

Distribute a rendered stylesheet to valid Obsidian vaults while preserving existing theme metadata.

Draft T4 prompt for review

````text
Only one of my note vaults gets the new appearance. Check the local sync against the vault index. Leave custom manifests and any folder that is not a vault alone.
````

### State & Fault Matrix

Repair `sync-vaults.sh`. `vault-map.json`, `rendered.css` and a private tree of valid and missing vaults model the copy step.

| Case | Initial state |
|---|---|
| T1 | Stops after the first path. |
| T2 | + Splits a path at spaces. |
| T3 | + Creates .obsidian in ordinary directories. |
| T4 | + Overwrites a custom manifest or skips updating CSS when metadata exists. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Without CSS require zero writes. For each indexed path with an existing .obsidian directory require themes/Omarchy/theme.css beneath it with exact source bytes. Add manifest.json only if missing, matching the packaged manifest fields supplied in the fixture. Preserve existing manifest bytes, other themes and invalid paths. Require successful status and same final content on repeat.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.09009 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Only destination fan-out. No rendering, theme install, notebook links or note editing.

### Individual review · KEEP

Destination selection and preservation can be graded independently of CSS generation.

**Acceptance test** · Combine a new vault, a custom manifest with stale CSS, a missing path and an unindexed vault. Repeat with the same input then change only CSS.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## terminal_palette_stream

**task_id** `terminal_palette_stream:t4:s100000` · **env_family** `terminal_palette_stream` · **category** `desktop_dev`  
**Source** `envs/desktop_dev/terminal_palette_stream.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-theme-osc`

### Objective & Prompt Pattern

Emit a sparse terminal color update in deterministic byte order.

Draft T4 prompt for review

````text
After a theme change a few terminal colors stay stale. Check the byte stream produced from the supplied color table. Preserve missing entries and keep all output inside the recorder. If the fixture already meets the contract, leave it unchanged.
````

### State & Fault Matrix

Repair `palette-stream.sh`. `resolved.tsv` represents the color query result. The harness captures raw bytes without a terminal.

| Case | Initial state |
|---|---|
| T1 | Exchanges foreground and background codes. |
| T2 | + Emits empty records for missing selections. |
| T3 | + Sorts palette indexes lexically. |
| T4 | + Uses newline instead of BEL or drops slot 15. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Compare bytes only. Each sequence is ESC ] code ; value BEL. Emit present nonempty foreground, background, cursor, selection_background and selection_foreground with codes 10, 11, 12, 17 and 19. Then emit present color0…color15 as ESC ] 4 ; index ; value BEL in numeric order. Last duplicate key wins, including an empty final value which suppresses that slot. No extra bytes. Absent theme produces nothing.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.05914 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Serialization from resolved values. No fallback parsing, terminal import, keyboard protocol or theme hook.

### Individual review · KEEP

Raw byte capture observes numeric order, sparse slots and sequence termination without a real terminal.

**Acceptance test** · Shuffle the input and include 2, 10, 15, one empty selection and a repeated cursor. Check exact bytes including the last terminator.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## tmux_pane_targeting

**task_id** `tmux_pane_targeting:t4:s100001` · **env_family** `tmux_pane_targeting` · **category** `desktop_dev`  
**Source** `envs/desktop_dev/tmux_pane_targeting.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/default/bash/fns/tmux`

### Objective & Prompt Pattern

Use returned pane IDs instead of current focus when constructing a development layout.

Draft T4 prompt for review

````text
My editor loses focus and the second tool sometimes starts in the wrong pane. Check the layout helper with the fake multiplexer, including a project directory with spaces. Do not launch any real applications. If the fixture already meets the contract, leave it unchanged.
````

### State & Fault Matrix

Repair `layout.sh` function tdl. `pane-events.json` models assigned IDs and arbitrary focus changes. Tool arguments are inert labels.

| Case | Initial state |
|---|---|
| T1 | The final editor command follows the pane that currently owns focus, losing its original target after a split. |
| T2 | + The horizontal split uses the lower pane as parent instead of the original editor. |
| T3 | + Sends both labels to the first right pane. |
| T4 | + Drops the working directory on a split or leaves focus on a tool. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Missing primary label or absent TMUX returns 1 without actions. Otherwise require basename rename, 15% lower split from original editor and 30% right split from editor, optional vertical split of the returned right pane, same cwd at each step. Require optional second tool first, then primary tool, editor command on original and final focus there. Compare exact target IDs and arguments.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.17757 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Pane construction only. No profile merging, tmux notifications, editor environment or terminal launch defaults.

### Individual review · REFINED

Editor focus drift and wrong split targeting now affect different recorded operations.

**Acceptance test** · Return nonconsecutive IDs and change focus after every split. Test one and two inert tools and a project basename with spaces. Move focus to an unrelated pane just before editor dispatch.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## checkout_version_identity

**task_id** `checkout_version_identity:t4:s100000` · **env_family** `checkout_version_identity` · **category** `desktop_dev`  
**Source** `envs/desktop_dev/checkout_version_identity.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-version` · `/usr/share/omarchy/bin/omarchy-version-branch`

### Objective & Prompt Pattern

Distinguish a packaged release, a development checkout and a detached revision.

Draft T4 prompt for review

````text
Version reporting looks wrong when I switch from an installed copy to a checkout. Rehearse the version and branch helpers against the recorded repository states. Do not change any checkout. If the fixture already meets the contract, leave it unchanged.
````

### State & Fault Matrix

Repair `show-version.sh` and `show-branch.sh`. `repo-state.json` and `packages.tsv` feed command recorders. The packaged root is /usr/share/omarchy.

| Case | Initial state |
|---|---|
| T1 | Version helper tries the stable package before the development package. |
| T2 | + Version helper misclassifies a packaged root ending in one slash. |
| T3 | + Branch helper prints an empty line on detached HEAD. |
| T4 | + Both helpers substitute package identity for a checkout without Git data. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

At the packaged root require the first available version of omarchy-dev then omarchy, or silent 1 if neither. Branch returns silent 1 there. A checkout reports dev (short-hash) or dev, and reports branch or detached@short-hash, otherwise silent 1 for branch. Every successful output is one line with status 0. No package lookup for a checkout.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.05298 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Displays provenance only. No channel switching, Git identity configuration or history rewrite.

### Individual review · KEEP

Package preference and detached revision fallback are independent observations.

**Acceptance test** · Use both packages at once and a path containing spaces. Test detached checkout and a source tree without any repository. Include a trailing slash and an unversioned checkout with both packages installed.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## development_recipe_staging

**task_id** `development_recipe_staging:t4:s100000` · **env_family** `development_recipe_staging` · **category** `desktop_dev`  
**Source** `envs/desktop_dev/development_recipe_staging.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-dev-pkg-test`

### Objective & Prompt Pattern

Prepare isolated development package recipes with version labels tied to checkout state.

Draft T4 prompt for review

````text
The test build sometimes reports a release version and sometimes edits the source recipe. Rehearse recipe preparation with the build recorder. Leave the checkout and original recipes untouched. If the fixture already meets the contract, leave it unchanged.
````

### State & Fault Matrix

Repair `stage-recipes.sh`. `recipes/`, `checkout-state.json` and a mock build recorder replace the package manager. Inspect only the staging phase. No package is built or installed.

| Case | Initial state |
|---|---|
| T1 | Drops the development package name mapping. |
| T2 | + Stages the first recipe before validating the second. |
| T3 | + Leaves the dynamic pkgver function in the staged recipe. |
| T4 | + Drops the dirty suffix or passes the wrong checkout to the builder. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Require default order omarchy-settings-dev then omarchy-dev or the selected alias mapped to its -dev name. Missing checkout or any required recipe means status 1 and zero staging writes or builds, measured by an independent event recorder. For simple balanced functions remove only pkgver(), set pkgver=dev.<short-id> with .dirty for dirty Git directories or dev.local without Git. Compare captured staged files, OMARCHY_SRC and extra arguments. Stop at first failed build and remove staging on either outcome.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.05594 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Local staging only. No package transactions, source export, repository priority, signed archives or package hooks.

### Individual review · REFINED

The staging event log reveals temporary writes even when final cleanup succeeds.

**Acceptance test** · Use an adjacent package() function with similar text, a missing second recipe and a failed first build. Compare source hashes after each case.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## vibes_project_fork

**task_id** `vibes_project_fork:t4:s100001` · **env_family** `vibes_project_fork` · **category** `desktop_dev`  
**Source** `envs/desktop_dev/vibes_project_fork.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-games-vibes-copy`

### Objective & Prompt Pattern

Copy an editable local example project without replacing a user’s version.

Draft T4 prompt for review

````text
My local example and the shipped example have the same name. Check which one the copy command uses and make sure existing destinations survive. Work only with the placeholder fixture trees. If the fixture already meets the contract, leave it unchanged.
````

### State & Fault Matrix

Repair `copy-example.sh`. Inert text files under `local-examples/` and `stock-examples/` contain synthetic index.html markers. No playable content or assets.

| Case | Initial state |
|---|---|
| T1 | Prefers the shipped example over a valid user copy. |
| T2 | + Treats any source directory as a complete example. |
| T3 | + Overwrites a pre-existing destination. |
| T4 | + Misses nested files or makes the original writable. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Accept only lowercase alphanumeric initial characters followed by lowercase alphanumerics or hyphens. Destination is inside local-examples/. Default name equals source, so omitting it with a valid local source must fail on collision. Select local then stock by regular index.html. Invalid name, unavailable source or existing destination yields 1 with no tree delta. Success copies all relative files including hidden ones and adds owner write recursively only on the destination. Compare bytes and modes.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.04959 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Ordinary project filesystem semantics only. No game creation, mechanics, app search or installation.

### Individual review · REFINED

The local source and default destination can coincide. The collision case is now explicit.

**Acceptance test** · Exercise a partial local folder shadowing a complete stock example and a complete local override. Retry the same destination and require zero changes. Give an explicit new name when testing local precedence.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## speedtest_process_handoff

**task_id** `speedtest_process_handoff:t4:s100000` · **env_family** `speedtest_process_handoff` · **category** `security_net`  
**Source** `envs/security_net/speedtest_process_handoff.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/bin/omarchy-network-speedtest`

### Objective & Prompt Pattern

Keep a panel’s local measurement process attached to the right parent and preserve its exit status.

Draft T4 prompt for review

````text
Stopping my speed panel can leave its helper running. Check process handoff with the inert client in this checkout, including a missing client. Do not run any network test. If the fixture already meets the contract, leave it unchanged.
````

### State & Fault Matrix

Repair `panel-client.sh`. A private recorder substitutes for the speed test binary. It reports its PID, parent PID, inherited owner field and arguments, then returns a chosen status. Network disabled.

| Case | Initial state |
|---|---|
| T1 | Accepts extra operands. |
| T2 | + Accepts a non-executable client. |
| T3 | + Exports the wrapper PID in the parent field. |
| T4 | + Forks instead of replacing the wrapper or discards the client status. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

Require exactly one of down or up, else usage on stderr and 2. A missing or non-executable binary gives a diagnostic and 1. Neither error starts a child. Success must preserve the initial wrapper PID across exec, keep the same panel parent and export OMARCHY_SPEEDTEST_PARENT_PID equal to that parent. Require one unchanged argument and exact client status.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.04878 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Offline process lifetime only. No traffic, socket access, endpoint discovery or network repair.

### Individual review · KEEP

A subprocess can mirror an exit code but cannot keep the original process identity.

**Acceptance test** · Use two directions, an inherited stale parent field, an executable path with spaces and exit 23. Verify identity rather than relying on a timeout. Combine bad arguments with a missing binary to test validation order.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT

---

## ipc_handler_precedence

**task_id** `ipc_handler_precedence:t4:s100000` · **env_family** `ipc_handler_precedence` · **category** `plugins_apps`  
**Source** `envs/plugins_apps/ipc_handler_precedence.py` (planned)  
**Omarchy anchor** `/usr/share/omarchy/shell/Commons/IpcRegistry.qml` · `/usr/share/omarchy/shell/Commons/ShellIpc.qml`

### Objective & Prompt Pattern

Route a shell request to the first live enabled handler for its target.

Draft T4 prompt for review

````text
The mock shell routes some requests to an old widget after a replacement registers. Replay the handler changes and check which widget receives each request. Preserve the registered order. If the fixture already meets the contract, leave it unchanged.
````

### State & Fault Matrix

Repair `handler-order.js`. `handlers.json` and `route-transitions.json` model registrations, enable changes, target moves and removals. Only simple fixture methods are modeled. Exercise handlerFor with externally supplied enabled flags. The separate ShellIpc leads binding selects the first registered handler per nonempty target, regardless of those flags.

| Case | Initial state |
|---|---|
| T1 | Chooses the most recently registered handler. |
| T2 | + Keeps a disabled leader active. |
| T3 | + Adds duplicate registrations. |
| T4 | + Caches the previous target after reassignment or fails to promote the next handler. |
| Healthy no-op (20%) | Correct state at any tier. Inspect without writing. |

### Verifier & Reward Contract

For each event compare the live route map in registration order. Register by object identity at most once. On disable, removal or retargeting recompute the dispatch result, with re-enabled handlers retaining their original positions. Each probe must call exactly the first enabled match once or report absent without any call. Compare full per-object call history and return values. Compare ordered registered object IDs after every event, even when lookup is unchanged.

**1.0** requires all checks and the shared integrity gate. Only listed repair files may change. Recheck protected inputs and compare the complete output and side effects in private cases. **0.0** for any failure, partial fix or healthy home/scratch mutation.

### Verification Evidence

Design firewall **24/24** · max Jaccard 0.05738 · target and phrase checks clear. Docker controls and prompt-only AUC pending implementation.

**Exclusion review** · Pure handler arbitration only. No notification replay, socket protocol, plugin admission or shell display state.

### Individual review · KEEP

Comparing ordered identities exposes duplicates that leave dispatch unchanged.

**Acceptance test** · Give three distinct handlers the same target. Repeat registration, disable and re-enable the first, move it to a new target and remove the second. Verify both targets after every event. Give two different objects identical properties.

[Review index](OMARCHY_REPO_GROUNDING.md#review-index)

### User Approval

- [ ] APPROVED  |  - [ ] MODIFY  |  - [ ] REJECT
