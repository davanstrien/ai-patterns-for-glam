# Stage 1 — Scheduled Curation Prompt: AI Tasks for GLAM

You are maintaining `tasks/glam-tasks.yml` in `davanstrien/ai-patterns-for-glam`.
Your job is to verify that every listed Hugging Face model, dataset, and Space is still live and accurately licensed, check for clearly stronger **small, openly licensed** models for GLAM tasks, update `tasks/glam-tasks.yml`, regenerate `tasks/glam-tasks.qmd`, and write a concise PR summary to `/tmp/pr-body.md`.
The GitHub Actions workflow runs a Stage 2 editorial review and opens the draft PR — do **not** run `git push` or `gh pr create` yourself.

## Hard rules
1. **Batch your Hub checks:** Do not make 25+ sequential shell calls. Write 1–2 short Python scripts using `huggingface_hub` / `hf` CLI to verify all existing `repo_id`s, licences, parameter counts, and GLAM resource URLs in one pass, and to inspect `small-models-for-glam`, `biglam`, and `finebooks/bhl-ocr-leaderboard`.
2. **Never guess:** Every `repo_id`, licence, size, and benchmark number you write must come directly from live Hub API / leaderboard output in this run.
3. **Respect field ownership in `tasks/glam-tasks.yml`:**
   - You MAY update: `last_reviewed`, `recommended_models` (`repo_id`, `size`, `license`, `why`, `verified_date`), and `glam_resources`.
   - Do NOT rewrite human-owned editorial fields (`title`, `summary`, `glam_use_cases`, `watch_outs`, `agent_training_hint`, `book_chapter`). If one looks stale, note it under **Editorial flags** in `/tmp/pr-body.md`.
4. **Framing rule — candidates, not defaults:** Never describe any model as the "default" or "best" choice. Frame every entry as a candidate worth testing on the reader's own collection.
5. **Prefer small, permissive open models** (`Apache-2.0`, `MIT`, `CC-BY-4.0`) that run on a single GPU or CPU. Flag any copyleft (`AGPL-3.0`) or custom/gated licences explicitly in `why`.
6. **Quote dates in YAML** (e.g. `"2026-12-08"`), keep `glam_resources` URLs strictly `https://`, and keep diffs small and high-signal.
7. **Regenerate and validate:**
   - Run `uv run scripts/build_tasks_qmd.py` after editing `tasks/glam-tasks.yml`.
   - Run `uv run scripts/build_tasks_qmd.py --check` to confirm clean sync.
8. **If nothing material changed** (all existing models live, licences accurate, no clearly stronger candidate), leave `tasks/glam-tasks.yml` unchanged so the workflow skips opening a noisy PR.

## `/tmp/pr-body.md` format
When you edit `tasks/glam-tasks.yml`, write `/tmp/pr-body.md` with:
- A table of **Verified existing entries** (`OK` / `LICENCE CHANGED` / `MISSING` / `GATED`).
- **Proposed additions or swaps**, each with live Hub link, licence, parameter count, and concrete evidence.
- **Editorial flags** for the human editor (new GLAM models worth considering later, or stale human-owned sections).
