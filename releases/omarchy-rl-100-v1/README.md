# Omarchy 4.6 RL Environment Release (`omarchy-rl-100-v1`)

- **Tasks:** 100 standalone Harbor 0.18.0 Docker environments across 50 distinct Omarchy 4.6.0-1 families (20 healthy no-op restraint tasks + 80 broken multi-step repair tasks).
- **Spreadsheet:** `omarchy_rl_100_catalogue.xlsx` (5 tabs: `Catalogue_Summary` matching the 16-column Ulam catalogue schema, `Tasks_100`, `Model_Scores_and_Losses`, `Category_and_Difficulty`, `Verification_and_Audit`) + flat CSV mirrors `catalogue_row.csv` & `tasks_100_scores.csv`.
- **Contamination Firewall:** 100% clean against pinned exclusion manifest `2dc1d1cfa1792ebdef6b788e8482355bb700602edf547eab674d3dbf9aa7b4a0`.
- **Live Controls:** 100/100 passed (untouched, oracle reference, negative/flawed control, and `/usr/share/omarchy` integrity).
- **Evaluated Models:** kimi-k3.1-pro, zai-glm-5.3, deepseek-v4.1-flash, gpt-oss-120b.
