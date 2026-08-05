# 0003 — Run PostgreSQL in Docker

**Status:** Accepted
**Date:** 2026-08-05

## Terms used in this document

- **Container** — a sealed box that runs a program along with everything it needs: its own
  libraries, config, and miniature operating system. It does not install anything onto the
  host machine and does not interfere with it.
- **Image** — the recipe a container is built from. `postgres:18` is an official published
  image. Running a container from an image requires no installation step.
- **Docker Compose** — a tool that reads a `docker-compose.yml` file describing one or more
  containers, and starts them with a single command.
- **Volume** — storage that outlives a container. Without one, deleting the container deletes
  the database contents.
- **CI (Continuous Integration)** — a service that automatically runs the test suite on a
  fresh machine every time code is pushed. This project will use GitHub Actions.

## Context

The development machine already has PostgreSQL 18.4 installed natively as a Windows service,
so a database is available without any additional tooling. Docker 29.6.1 is also installed.

The choice is not really between two ways of running a database. It is about **where the
database setup lives**: undocumented on one developer's machine, or as a committed file in
the repository.

## Decision

Run PostgreSQL in a Docker container, defined by a `docker-compose.yml` committed to the
repository.

Rejected alternatives:

- **Native PostgreSQL 18.4 install** — already working and one less layer to debug through,
  which has real value for a beginner. Rejected because the setup would exist only on this
  machine, resetting a damaged database would be a manual multi-step process, and CI requires
  a containerised database regardless — meaning the work is deferred, not avoided.
- **SQLite** — no server at all; the database is a single file. Simplest possible option and
  adequate for learning the API layer. Rejected because it diverges from the stack committed
  to in the README and lacks PostgreSQL features needed from Milestone 2 onward. Switching
  later would require rewriting the persistence layer.

## Consequences

**Positive**

- The database version and configuration are versioned alongside the code. There is no
  possibility of one environment silently running a different PostgreSQL version.
- Anyone cloning the repository runs `docker compose up` and has a working database. No setup
  instructions to follow and no installer to run.
- The database is disposable. `docker compose down -v` destroys it; `up` recreates it clean in
  seconds. This matters more than it appears — the schema will be broken repeatedly while
  learning, and a fast reliable reset removes the fear of experimenting.
- Local development and CI run against the same database image, avoiding the common failure
  where tests pass locally and fail in CI due to environment differences.

**Negative — accepted costs**

- One additional concept to learn during a period already dense with new material.
- One more layer between a symptom and its cause. A connection failure could now be the
  application, the container, the port mapping, or the Docker daemon itself.
- The first startup downloads the image, which is slow. Subsequent starts are fast.
- Docker Desktop must be running before the application will work. This is a new and
  non-obvious failure mode.

## Notes

### Host port is 5434, not 5432

Two things already occupy the usual ports on this machine:

- **5432** — the native PostgreSQL 18.4 Windows service.
- **5433** — a PostgreSQL container belonging to an unrelated local project
  (`semantic-search-middleware-db-1`).

The container is therefore published on **5434**. Inside the container PostgreSQL still listens
on the standard 5432; only the host-side number changes. Connecting from the host to port 5434
and asking the server which port it is on returns 5432 — correct, and confirmation that the
forwarding works rather than a sign of misconfiguration.

The native Windows service is left running and untouched. Stopping it would free 5432, but
changes the machine's configuration for the sake of a cosmetic port number.

### PostgreSQL 18 changed the volume mount path

Every PostgreSQL image up to version 17 expected the data volume at
`/var/lib/postgresql/data`. Version 18 expects it one level up, at `/var/lib/postgresql`, and
creates version-specific subdirectories underneath so that major-version upgrades work.

Mounting the old path against an 18 image produces a container that starts, reports
`unhealthy`, and silently refuses connections — the explanation appears only in
`docker compose logs`. This was hit during setup. Most tutorials and examples online still
show the pre-18 path.
