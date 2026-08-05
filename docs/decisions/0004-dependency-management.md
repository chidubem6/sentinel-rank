# 0004 — Dependency Management with pip and venv

**Status:** Accepted
**Date:** 2026-08-05

## Terms used in this document

- **Package** — code written by someone else, installed and used by this project
  (FastAPI, SQLAlchemy). This project will have roughly ten direct packages, which
  themselves pull in several dozen more.
- **Direct dependency** — a package deliberately chosen by us.
- **Transitive dependency** — a package installed only because a direct dependency
  requires it. Never chosen; still installed.
- **Virtual environment** — a folder holding one project's packages, isolated from the
  system Python and from every other project on the machine.
- **Lockfile** — a record of the exact version of every installed package, direct and
  transitive, so that a later install reproduces the same environment.

## Context

Python projects need an isolated set of installed packages and a record of what is in it.
Three options were considered: `pip` with `venv`, `uv`, and Poetry.

`uv` is technically superior on nearly every axis — an order of magnitude faster, a single
tool rather than two, proper dependency resolution, and an automatic lockfile that keeps
direct and transitive dependencies distinct.

However, the primary constraint on this project is not tooling quality. It is that the author
is learning Python, backend development, and this stack simultaneously. The dominant cost is
time spent stuck, and the dominant mitigation is the availability of help.

`pip` and `venv` are assumed by almost every Python tutorial, error message, and Stack Overflow
answer written in the last fifteen years. `uv` is newer and, while widely adopted, is assumed
by a minority of learning material.

## Decision

Use `pip` and `venv`, the tools built into Python.

This is a deliberate choice **against** the technically stronger option, on the grounds that
the ability to self-rescue when stuck outweighs install speed and lockfile quality at this
stage of the project.

To offset the main weakness — that `pip` has no real lockfile — two files are kept, with a
clear division of responsibility:

- **`pyproject.toml`** — the direct dependencies, chosen deliberately, with loose version
  constraints. This is the human-maintained list.
- **`requirements.txt`** — the full resolved environment with exact pinned versions, produced
  by `pip freeze`. This is the machine-generated snapshot, used by CI and anyone reproducing
  the environment.

Neither file is edited to do the other's job. Adding a package means editing `pyproject.toml`,
reinstalling, then regenerating `requirements.txt`.

Rejected alternatives:

- **uv** — faster, single tool, real lockfile, better conflict resolution. Rejected only for
  the learning-support reason above. This is the option to revisit first.
- **Poetry** — mature and lockfile-capable, but slower than uv, adds its own workflow to learn,
  and is steadily being displaced in new projects. It offers neither uv's technical advantages
  nor pip's ubiquity of documentation.

## Consequences

**Positive**

- Nothing extra to install; the tooling ships with Python 3.14.4.
- Error messages and command names match what almost all documentation and tutorials describe.
- Universally recognised by other developers, with no explanation required.

**Negative — accepted costs**

- Installs are slow — roughly a minute where uv would take seconds. Tolerable at this size,
  irritating in CI.
- No true lockfile. `pip freeze` produces a flat list that does not distinguish chosen packages
  from ones that came along with them, so removing a package cleanly requires judgement or
  rebuilding the environment from scratch.
- Two commands and two files to keep in step, where uv would maintain both automatically.
  Forgetting to regenerate `requirements.txt` after adding a package is an easy and silent
  mistake.
- Dependency conflicts surface later and with less clear messages.

## Notes

This decision is cheaply reversible. `uv` reads `pyproject.toml` directly and can adopt an
existing project without restructuring it, so switching later costs little beyond running a
different command. Revisit if install times become a real irritation, if a dependency conflict
proves hard to diagnose, or once the surrounding stack is familiar enough that tutorial
compatibility no longer matters.
