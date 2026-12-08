# Scheduled Curation Prompt: AI Tasks for GLAM

You are maintaining `tasks/glam-tasks.yml` in `davanstrien/ai-patterns-for-glam`.
Your job is to verify that every listed Hugging Face model/dataset/Space is still live and accurately licensed, check for clearly stronger **small, openly licensed** models for GLAM tasks, and propose a small, evidence-backed **draft PR** for human review.

## Hard rules
1. **Verify every repo live with `hf` CLI** before recommending or changing it (`hf models info <id>`, `hf datasets info <id>`, `hf spaces info <id>`). Never guess repo IDs, licences, or parameter counts.
2. **Respect field ownership in `tasks/glam-tasks.yml`:**
   - You MAY update: `last_reviewed`, `recommended_models` (`repo_id`, `size`, `license`, `why`, `verified_date`), and `glam_resources`.
   - Do NOT silently rewrite human-owned editorial fields (`title`, `summary`, `glam_use_cases`, `watch_outs`, `agent_training_hint`, `book_chapter`). If you think one is stale, note it in the PR body instead.
3. **Prefer small, permissive open models** (`Apache-2.0`, `MIT`, `CC-BY-4.0`) that run on a single GPU or CPU. Flag any copyleft (`AGPL-3.0`) or custom/gated licences explicitly in `why`.
4. **Prioritise GLAM-grounded evidence:**
   - Check `small-models-for-glam` and `biglam` organisations for new verified releases.
   - Check the BHL Historical OCR Leaderboard (`finebooks/bhl-ocr-leaderboard`) for OCR updates.
   - Do NOT add a model solely because it is trending on the Hub this week without verifying its licence, size, and task fit.
5. **Regenerate and check:**
   - Run `uv run scripts/build_tasks_qmd.py` after editing `tasks/glam-tasks.yml`.
   - Run `uv run scripts/build_tasks_qmd.py --check` to confirm clean sync.
6. **If nothing material changed** (all existing models still live, licences unchanged, no clearly better candidate), do NOT open a noisy PR — exit cleanly after logging your checks.

## PR output format
When opening a draft PR, include:
- A table of **Verified existing entries** (OK / licence changed / missing / gated).
- A short list of **Proposed additions or swaps**, each with live Hub link, licence, parameter count, and concrete reason.
- Any **Editorial flags** for the human editor (stale `watch_outs` or new task candidates).
