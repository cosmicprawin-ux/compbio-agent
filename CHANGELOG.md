# Changelog

## 0.5.0

- **Retrieval & context architecture:** Zero-dependency field-weighted BM25/IDF ranking across `462` SHA-256-pinned skills (`372` scientific across `35` workflows + `90` operational), compound/hyphen normalization, `find_workflows` lookup, KV-cache-stable static system prompt, Markdown dynamic context sections, 65K+ context scaling (`max_prompt_chars=192000`, `max_tokens=8192`), and rolling `Project Brief` compaction.
- **Interactive terminal UX:** Live SSE token streaming, distinct bold-cyan `You ›` / bold-green `CompBio` terminal styling with `--no-color`/`NO_COLOR` fallback, plain-Unicode math/LaTeX cleanup, human-readable Plan Summary Cards, and zero-LLM local REPL commands including host-only `/approve <id>` (with explicit `yes/no` confirmation) and `/job <job_id>`.
- **Biophysics toolbelt, workspace files & opt-in public bio APIs:** Local read-only parsers (`inspect_structure`, `inspect_md_log`, `inspect_table`, `inspect_fasta`), AST-sandboxed scientific calculator (`calc`), isolated session workspace or `--workdir` folder/script creation (`create_workspace_folder`, `write_workspace_file`), inline `script_content` job staging, typed workflow recipes (`recipes_dir`, `list_recipes`, `prepare_recipe`), and default-off `fetch_bio_record` + `download_bio_file` over IP-pinned TLS.
- **Slurm & GPU execution safeguards:** Single-pass streaming SHA-256 input staging (exposed in both `$COMPBIO_INPUT_DIR` and `work/`), `inputs_from_plan` and `after_plan_id` multi-step pipeline chaining, opt-in `clean_env` isolation, `--dependency=afterok`, `--array`, `--qos`, `--signal`, `log_checks`, read-only `check_cluster_resources`/`preflight_check`, NFS readback retry/backoff, and `/proc` descendant-PID GPU SM telemetry compatible across `A100` (baseline), `H100`, and `H200` hardware.

## Initial Public Release

- Establish the local-first LangGraph research assistant for stock Gemma 4 31B Instruct with version-pinned skill catalogs (`skills/execution/` and optional `skills/sites/palmetto/`), scoped read-only workspace inspection, sealed Slurm job planning with exact host-side approval, and an offline `compbio-agent demo` walkthrough.
