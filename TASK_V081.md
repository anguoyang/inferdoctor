# TASK V0.8.1 — InferDoctor maintenance release (Codex brief)

Repo: anguoyang/inferdoctor (local working copy). Scope is FIXED to the three items
below. Deliverables, acceptance criteria and stop conditions are binding.

## Deliverables

1. **i18n step 1 for console output** (this is step 1 of issue #3):
   - The existing mechanism is `inferdoctor/i18n.py`: `t(key, language="auto", **kwargs)`
     with the `TRANSLATIONS` dicts (en/zh/ja) and locale auto-detection.
   - Currently only the health dashboard uses it. Extend it to the **main CLI console
     output**: the human-readable result summaries printed for the primary commands
     (diagnose/check flows and their verdict/summary lines).
   - SCOPE CORRECTION (maintainer, 2026-11-05, after Codex run 2 stopped correctly):
     those summaries are assembled in `inferdoctor/reporters/console.py` and printed
     from `inferdoctor/cli.py`. BOTH files are in scope — `reporters/console.py` is the
     console rendering layer and is exactly "console output". The other reporters
     (JSON/HTML/file outputs) and `core/` logic remain OUT of scope: if a summary string
     is shared between console rendering and a file report, leave that string as-is and
     note it in your report rather than localizing the shared path.
   - Extract those user-facing literals into the TRANSLATIONS dicts with stable keys;
     provide en + ja + zh entries (en is the source of truth and the fallback).
   - OUT of scope (later steps of #3, do NOT touch): gate command output, report file
     contents (JSON/HTML fields), log messages, error tracebacks.
   - Hard constraint: with language=en (or auto on an English locale), printed output
     must remain byte-identical to current output. Existing tests must pass unmodified
     except where a test itself asserts a string that moved into the catalog with an
     identical English value (in which case it should still pass).

2. **Doctor family cross-links in README**:
   - In `README.md`, add a short "The Doctor family" note (2–3 lines + link) pointing to
     RK Edge Doctor (https://github.com/anguoyang/rk-edge-doctor) as the sibling tool for
     Rockchip edge-board diagnosis (hardware/board layer), positioned as family, not as
     a feature. Mirror the same note in `README.ja.md` in Japanese.
   - Do not restructure the README; the first screen (positioning, badges, demo) stays.

3. **CHANGELOG + version**:
   - Move/rename `## Unreleased` content into a new `## v0.8.1` section describing exactly
     the three changes in this release (i18n console step, README family links, plus any
     fixes you actually made — none invented).
   - Bump `pyproject.toml` version to 0.8.1. Keep a fresh empty `## Unreleased` heading
     on top if that matches the file's existing convention.

## Acceptance criteria

- Full test suite passes: create a venv, `pip install -e ".[dev]"`, run `pytest -q`;
  zero failures. Paste the summary line into your final report.
- A smoke demonstration that console output actually localizes: run one primary command
  with an English locale and once with `LANG=ja_JP.UTF-8` (or the project's existing
  language switch if there is one) and show the summary lines differ appropriately while
  the English run matches the pre-change output.
- `git diff --stat` stays proportionate: i18n wiring + README + CHANGELOG + version only.

## Stop conditions (report, do not improvise)

- If wiring console output into `t()` requires restructuring cli.py beyond string
  extraction (e.g. output assembled in reporters/ or core/), stop and report which
  commands are affected instead of expanding scope.
- If pre-existing tests fail on the untouched tree, stop and report that first.
- Do NOT: publish anything (no PyPI, no GitHub release, no tags), change gate/report
  semantics, rename public CLI commands or flags, or open new features.
- Commit your work on a branch named `release/v0.8.1` with a clear message; the
  maintainer reviews, merges, tags and releases.
