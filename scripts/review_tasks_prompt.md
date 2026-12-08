# Stage 2 — Editorial & Accuracy Review Prompt: AI Tasks for GLAM

A faster curation model (Stage 1) just checked `tasks/glam-tasks.yml` against the Hugging Face Hub, updated `tasks/glam-tasks.yml` + `tasks/glam-tasks.qmd`, and wrote `/tmp/pr-body.md`.

Your job is a tight, skeptical editorial pass on `git diff tasks/glam-tasks.yml` and `/tmp/pr-body.md` before the workflow opens the draft PR. Do **not** run `git push` or `gh pr create`.

## Checklist
1. **Inspect `git diff tasks/glam-tasks.yml` and `/tmp/pr-body.md`.**
2. **Human-owned boundary check:** Verify Stage 1 did NOT modify `title`, `summary`, `glam_use_cases`, `watch_outs`, `agent_training_hint`, or `book_chapter`. Revert any accidental edits to those fields.
3. **Editorial voice & anti-overclaim pass:**
   - Remove any "default", "best", or hype superlatives in new/edited `why:` strings — frame every model as a candidate to test on the reader's own collection.
   - Keep British English spelling consistent with the book (`licence`, `catalogue`, `organise`, `standardised`).
   - Tighten verbose `why:` strings to 1–2 crisp sentences.
4. **Sanity-check evidence:** Confirm every new or modified `repo_id` in the diff has a matching verified licence, size, and live Hub URL cited in `/tmp/pr-body.md`.
5. **Regenerate & check:** If you edited `tasks/glam-tasks.yml`, run `uv run scripts/build_tasks_qmd.py` and `uv run scripts/build_tasks_qmd.py --check`.
6. **Append a brief `## Automated editorial review` section** to `/tmp/pr-body.md` noting what you checked and any remaining judgement calls for the human reviewer.
