# 0006 — Continuous Integration

**Status:** Accepted
**Date:** 2026-08-06

## Context

Until now, "the tests pass" has meant "the tests passed on Chidubem's laptop." That machine has
a virtual environment built up over several sessions, a `.env` file, and whatever else has
accumulated. Two failures are invisible from inside it:

- **`pyproject.toml` may be incomplete.** It lists direct dependencies by hand (ADR 0004). If it
  omits a package the code imports, everything works locally — because the package is installed
  — while a fresh clone of the repository cannot run at all. Nothing currently checks this.
- **A file may never have been committed.** Code that exists on disk but not in git passes every
  local test and is simply absent from the repository.

Separately, `CLAUDE.md` now states that tests must pass before a pull request opens. That is
currently a promise rather than a rule, and unenforced promises decay quietly.

Terms, defined once:

- **Continuous integration (CI)** — a service that checks out the repository onto a clean
  machine and runs an agreed set of checks, automatically, on every change.
- **Workflow** — the file describing those checks. GitHub runs any file under
  `.github/workflows/`.
- **Matrix** — running the same job several times over different inputs, here Python versions.
- **Linter** — a tool that reads code without running it and reports likely mistakes, such as an
  import that is never used or a name that is never defined.
- **Formatter** — a tool that rewrites code into one consistent layout, removing style from the
  set of things anyone has to think about.

## Decision

Add a GitHub Actions workflow, `.github/workflows/tests.yml`, that on every pull request and
every push to `main` installs the project from scratch and runs formatting, linting, and tests.

### Install from `pyproject.toml`, not `requirements.txt`

The install step is `pip install -e ".[dev]"`. This is the check that matters most today: it
fails if `pyproject.toml` does not list everything the code needs. Installing from
`requirements.txt` would defeat the purpose, since that file is a `pip freeze` of the very
environment whose completeness is in question.

### Test on Python 3.12 and 3.14

`pyproject.toml` claims `requires-python = ">=3.12"` and nothing has ever verified it — all
development has been on 3.14. Testing the oldest supported version turns that claim into
something checked rather than asserted. It also de-risks the fallback already anticipated for
Milestone 3, where the scientific stack may not yet support 3.14.

`fail-fast: false` so both versions always run to completion. Otherwise a 3.12 failure would
cancel the 3.14 run, and we would not know whether the problem was version-specific.

### Run on pull requests and pushes to `main`

Not on every push to every branch. The result matters at the moment of merging, which is the
pull request. Running on every intermediate commit produces failures on work-in-progress that
was already known to be broken, which trains everyone to ignore the signal.

The `push: main` trigger is not redundant with the pull-request one: it confirms `main` is still
green after a merge, which can differ from the pull request's result if `main` moved underneath
it.

### Include formatting and linting from the start

Chosen over tests-only. `ruff` is added as a development dependency and provides both, with a
conservative rule set (`E`, `F`, `I`, `UP`) covering layout, real mistakes such as unused
imports and undefined names, import ordering, and obsolete syntax. Nothing in the selected set
enforces taste.

CI runs `ruff format --check` and `ruff check` — both report and change nothing. A CI machine
must never rewrite code; it reports, and a human fixes it locally.

This bundles two new things into one change, which was the argument against it. Accepted because
the practices this repository is meant to demonstrate include automated style enforcement, and
retrofitting a formatter across a larger codebase later produces one enormous unreviewable diff.

## Consequences

**Positive**

- The claim that the repository is self-contained is now tested on every change, instead of
  being discovered false on a new machine months later.
- Support for Python 3.12 is verified rather than asserted.
- "Tests pass before merge" becomes visible on the pull request rather than remembered.
- Style is decided once by a tool, so no review time is spent on layout.

**Negative — accepted limitations**

- **Nothing enforces this yet.** A red result on a pull request can still be merged, because
  branch protection is not configured. Until it is, CI is information rather than a gate. This
  is the obvious next step and needs no ADR.
- **Python 3.12 is untested locally.** Only 3.14 is installed on the development machine, so a
  3.12 failure can only be discovered on CI, and can only be diagnosed by reading its logs.
- **The workflow will need extending, and soon.** Once events are persisted, tests will need a
  real PostgreSQL instance alongside the job. That is deliberately not built now: the simple
  version is small enough to understand completely, and extending something understood is easier
  than debugging a database, a workflow, and a new endpoint simultaneously.
- **A new failure mode is introduced.** CI itself can break — an action version deprecates, a
  runner image changes — producing failures unrelated to the code. This is the standing cost of
  the mechanism.
- **Linting will occasionally be wrong.** A rule will eventually flag something deliberate. The
  correct response is a narrowly scoped ignore with a comment explaining why, not disabling the
  rule globally.

## Notes

Adding `ruff` required one change to existing code: a docstring in
`src/sentinel_rank/domain/events.py` exceeded the 90-character line limit. `line-length = 90`
was chosen to match the width the existing code and its comments were already written to.
