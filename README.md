# TixFlow V2

**Event ticketing from the organizer's first draft to the scan at the door.**

TixFlow handles the whole ticketing workflow for live events. Organizers get onboarded and approved, publish events and design seat maps. Buyers hold seats atomically, pay, and receive signed QR tickets. Staff check them in once at the gate, and organizers and admins follow sales and attendance as they happen.

[![CI](https://github.com/nvtank/ticketflowv2/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/nvtank/ticketflowv2/actions/workflows/ci.yml)
![Node 24](https://img.shields.io/badge/node-24-339933?logo=node.js&logoColor=white)
![pnpm 10](https://img.shields.io/badge/pnpm-10.34.1-F69220?logo=pnpm&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6?logo=typescript&logoColor=white)

> [!NOTE]
> **Provenance.** This repository was imported from [`nvtank/ticketflow-aws`](https://github.com/nvtank/ticketflow-aws) at `91833bcc0048b596c2dbf7e9dc25358c77541daf` by the authenticated user `nvtank`. The import commits are labelled **SIMULATED IMPORT**. They spread author and date metadata across the W1–W9 windows by assigned role: `nvtank` for PM/CloudOps, `TuanAn0311` for architecture/backend and `nguyen-van-hoan` for frontend/API integration/browser E2E. That metadata is an organizing scheme and does not show who did the historical work. The code already existed in the source repository. Work merged after the import goes through ordinary reviewed pull requests. Details are in the [source manifest](docs/reference/SOURCE_IMPORT_MANIFEST.json) and the [reconstructed timeline](docs/reference/RECONSTRUCTED_IMPORT_TIMELINE.md).

## Contents

- [Features](#features)
- [Architecture](#architecture)
- [Getting started](#getting-started)
- [Testing](#testing)
- [Continuous integration](#continuous-integration)
- [Deployment](#deployment)
- [Documentation](#documentation)
- [Delivery tracking](#delivery-tracking)
- [Contributing](#contributing)

## Features

| Audience       | Capabilities                                                                                                                                                                                                                                                                                                                           |
| :------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Buyers**     | Event catalog with city, date and price filters and URL-synced state · artist pages · favorites · seat-level booking with live availability · checkout and payment status · QR tickets with a printable view · add-to-calendar (`.ics`) and sharing · paid-order email receipts with authenticated ticket links · in-app notifications |
| **Organizers** | Organization onboarding · event drafts, duplication and admin review · seat-map and pricing designer · staff assignment · sales, occupancy and check-in analytics · attendee CSV export · `/for-organizers` landing page                                                                                                               |
| **Staff**      | Mobile check-in scanner with one-time ticket redemption and a manual fallback                                                                                                                                                                                                                                                          |
| **Admins**     | Organization, user and event moderation · contact-message inbox · system monitoring                                                                                                                                                                                                                                                    |
| **Platform**   | Waiting room for high-demand on-sales · email/password and Google sign-in · rotating refresh-token sessions · signed, idempotent payment webhooks · audit log                                                                                                                                                                          |

Core guarantees:

- **No double-selling.** PostgreSQL row locks back seat holds, with Redis leases and a TTL on each hold. See [ADR-002](docs/adr/002-postgresql-seat-reservation.md).
- **The server decides what is paid.** The order amount is computed server-side. A return URL alone never marks an order paid. Only a verified provider callback does, and duplicate callbacks are idempotent. See [ADR-004](docs/adr/004-payos-webhook-idempotency.md).
- **Short-lived credentials.** Access tokens live only in memory. Refresh tokens sit in an HttpOnly cookie, rotate on every use, and replaying one revokes the session. See [ADR-003](docs/adr/003-session-and-token-model.md).

## Architecture

TixFlow is a pnpm TypeScript monorepo built as a modular monolith ([ADR-001](docs/adr/001-modular-monolith.md)).

| Workspace         | Stack                                                               | Responsibility                                                |
| :---------------- | :------------------------------------------------------------------ | :------------------------------------------------------------ |
| `apps/web`        | Next.js 16 (App Router), React 19, Tailwind CSS 4, TanStack Query 5 | Public site, booking flow, organizer, staff and admin areas   |
| `apps/api`        | NestJS 11, Prisma 7 (`@prisma/adapter-pg`), Socket.IO 4, ioredis    | Domain API, seat-hold lifecycle, settlement, realtime gateway |
| `packages/shared` | TypeScript, Zod 4                                                   | Contracts and validation shared by both apps                  |
| `packages/config` | TypeScript, ESLint                                                  | Base compiler and lint configuration                          |

The API is split into domain modules: `auth`, `users`, `organizations`, `events`, `booking`, `orders`, `payments`, `tickets`, `check-in`, `waiting-room`, `favorites`, `contact`, `notifications`, `analytics`, `discovery`, `admin`, `realtime`, `monitoring` and `health`.

```mermaid
flowchart LR
  B[Browser] -- "/api/v1/* (same origin)" --> W[apps/web · Next.js]
  W -- "rewrite to API_INTERNAL_URL" --> A[apps/api · NestJS]
  B -- "Socket.IO (direct)" --> A
  A --> P[(PostgreSQL)]
  A --> R[(Redis)]
  Pay[Payment provider] -- "signed webhook" --> A
```

- **Same-origin REST.** The browser never calls the API host directly for REST. `apps/web/next.config.ts` rewrites `/api/v1/*` to `API_INTERNAL_URL` on the server side.
- **Direct realtime.** Socket.IO connects straight to the API, so its origin must appear in the API's `CORS_ORIGINS`. If it is missing, realtime fails while REST still looks healthy.
- **Split hosting** ([CR-20261112-003](docs/qlda/changes/CR-20261112-003-vercel-hosting-split.md)). `apps/web` deploys to Vercel. `apps/api` needs a persistent process because of hold-expiry timers, the Socket.IO server and the database pool, so it runs in Docker.
- **Swappable PostgreSQL** ([CR-20261114-004](docs/qlda/changes/CR-20261114-004-supabase-postgres.md)). The database can be a local container or Supabase-hosted PostgreSQL. Only `DATABASE_URL` changes between them.

## Getting started

### Prerequisites

Node 24, pnpm 10.34.1, Docker Engine with Compose, Python 3 and Git.

### Run locally

```sh
pnpm install --frozen-lockfile
pnpm env:setup      # writes random secrets into .env without printing them
pnpm infra:up       # PostgreSQL and Redis on loopback
pnpm db:generate
pnpm db:migrate
pnpm db:seed
pnpm dev
```

| Service            | Address                                               |
| :----------------- | :---------------------------------------------------- |
| Web                | <http://127.0.0.1:3100>                               |
| API                | <http://127.0.0.1:4100/api/v1>                        |
| PostgreSQL / Redis | `127.0.0.1:55444` / `127.0.0.1:56394` (loopback only) |

The seed creates 8 demo events and 10 fictional artist profiles. Re-running it keeps existing demo passwords and sold inventory. To explore the admin area, sign in as `admin@tixflow.local` with the `DEMO_PASSWORD` from your root `.env` and open `/admin`. An account that already exists keeps its current password.

> [!IMPORTANT]
> Stop `pnpm dev` before you run `pnpm build` or `pnpm db:seed`. The API build replaces `dist/` while the dev watcher is reading it, and the watcher crashes. Restart `pnpm dev` afterwards.

Payments stay disabled (`PAYMENT_PROVIDER=disabled`) until you configure them. The mock provider only works in development and test.

### NixOS

Prisma publishes no engine for the `linux-nixos` target, so Prisma CLI commands fail with a 404 until a runnable engine is selected. With nix-ld enabled, run this after installing dependencies and again after any Prisma upgrade:

```sh
node scripts/setup-prisma-nixos.mjs
```

The script downloads the official engine for the exact commit your installed CLI expects and records its path in the gitignored `apps/api/.env`. It is idempotent and exits straight away on other distributions.

## Testing

| Layer         | Command                                                               | Notes                                                    |
| :------------ | :-------------------------------------------------------------------- | :------------------------------------------------------- |
| Static checks | `pnpm lint && pnpm typecheck && pnpm format:check`                    | ESLint runs with `--max-warnings 0`                      |
| Unit          | `pnpm test`                                                           | Vitest                                                   |
| Build         | `pnpm build`                                                          | All workspaces                                           |
| Integration   | `pnpm test:infra:up && pnpm test:db:prepare && pnpm test:integration` | Real PostgreSQL and Redis in an isolated Compose project |
| Browser (E2E) | `pnpm test:e2e:integration`                                           | Every Playwright suite, each with a fresh API process    |

The integration and browser stack runs as its own Compose project, `ticketflowv2-import-test`, on loopback ports `55443`/`56393` with ephemeral storage. The tests refuse to run against any other database.

The full set runs every suite on both `desktop-chromium` and `mobile-chromium`. The suites are `waiting`, `auth`, `events`, `booking`, `payments`, `checkin`, `google`, `experience`, `contact`, `a11y` (axe-core and reduced motion) and `favorites`. You can run a single suite with `node scripts/run-browser-regression.mjs <suite>` after `pnpm build`, and most have a `pnpm test:e2e:<suite>` shortcut. CI adds foundation and 320px responsive coverage on the third shard.

## Continuous integration

`.github/workflows/ci.yml` runs once per pull-request update and on every push to `main` or `develop`, and cancels superseded runs.

- **Application changes** build once, then fan out to three browser shards. Each shard has its own runner, test database and Redis. A production Docker/TLS smoke check runs in parallel, with dependency, browser and Next.js caches reused between runs.
- **Documentation-only changes** cover root Markdown files and Markdown or images under `docs/`. They run formatting and tooling tests only. JSON, executables, workflows and anything unclassified get the full pipeline.
- **`quality`** is the single required check. It validates every dependent job, so a skipped application job only passes when the change is explicitly classified as documentation.

To check the selection and shard rules locally, run `python3 scripts/test_ci_policy.py` and `node --test scripts/test-browser-regression.mjs`.

`.github/workflows/cd.yml` runs a health-gated rollout and automatic rollback against real containers on each push to `main`. Its remote deploy job stays visibly skipped, rather than silently passing, until AWS credentials are configured.

## Deployment

| Component  | Target                 | Notes                                                                              |
| :--------- | :--------------------- | :--------------------------------------------------------------------------------- |
| `apps/web` | Vercel                 | Root directory `apps/web`. Needs `API_INTERNAL_URL` and `NEXT_PUBLIC_REALTIME_URL` |
| `apps/api` | Docker (staging) / AWS | Persistent process. See the [staging runbook](docs/operations/STAGING.md)          |
| PostgreSQL | Container or Supabase  | Same schema and migrations either way; only `DATABASE_URL` differs                 |
| Redis      | Container              | Seat-hold leases, waiting-room queue, optional Socket.IO adapter                   |

The frontend has no database access and holds no database credentials. When the web app is hosted apart from the API, set `PUBLIC_WEB_ORIGIN` in the staging environment so that its origin reaches `CORS_ORIGINS`. `STAGING_ORIGIN` is reserved for the stack's own browser origin, and the tunnel script rewrites it automatically.

The Terraform in `infrastructure/aws/` provisions only ECR, VPC, OIDC, SSM, KMS and ACM. It contains **no compute, database or load-balancer resources**, has never been applied and is only statically validated. The gated procedure is in the [AWS runbook](docs/operations/AWS_RUNBOOK.md).

> [!CAUTION]
> No paid AWS resource, production or DNS change, or real payment has been carried out from this repository. Never apply this migration history to the earlier V2 prototype database. The imported schema replaces it and expects an isolated database and Compose project.

## Documentation

| Area                   | Location                                                                                     |
| :--------------------- | :------------------------------------------------------------------------------------------- |
| Architecture decisions | [`docs/adr/`](docs/adr/README.md)                                                            |
| Requirements           | [`docs/requirements/`](docs/requirements/)                                                   |
| Operations runbooks    | [`docs/operations/`](docs/operations/): staging, CD, AWS, backup/restore drill, quick tunnel |
| Operational evidence   | [`docs/operations/evidence/`](docs/operations/evidence/)                                     |
| Project management     | [`docs/qlda/`](docs/qlda/): WBS, scope baseline, change records, sprint artifacts            |
| Delivery data          | [`docs/project/`](docs/project/README.md): issue history, CSV exports, burndown charts       |
| Import reference       | [`docs/reference/`](docs/reference/): source manifest, role timeline, imported README        |

Evidence files record what was actually run, including failures and steps that were not verified. The preserved `docs/qlda` artifacts do not mean stakeholders have accepted the work. Reports inherited from the source repository are not new test results.

## Delivery tracking

The [Delivery board](https://github.com/users/nvtank/projects/2/views/2) has sprint views for [Sprint 1](https://github.com/users/nvtank/projects/2/views/4), [Sprint 2](https://github.com/users/nvtank/projects/2/views/5) and [Sprint 3](https://github.com/users/nvtank/projects/2/views/14), plus the [Baseline roadmap](https://github.com/users/nvtank/projects/2/views/6).

![Sprint 1 actual burndown](docs/project/burndown-s1.svg)
![Sprint 2 actual burndown](docs/project/burndown-s2.svg)

Completion dates come from real GitHub Issue and pull-request events, never from the reconstructed import commit dates. Baseline sprint windows are plan fields only. The chart data starts at the first actual GitHub observation on 2026-11-02. Current counts and the full event history are regenerated from the GitHub API in [`docs/project/`](docs/project/README.md) instead of being kept by hand.

## Contributing

Every change to `main` goes through a pull request. Branch protection requires:

- a passing `quality` check,
- at least one approving review from someone other than the last pusher (a new push dismisses stale approvals), and
- every review conversation resolved.

Branch names follow `feature/TF2-xxx-…`, `fix/…` or `docs/…`, and commits use [Conventional Commits](https://www.conventionalcommits.org/). Each pull request states the linked Issue/WBS item, the exact validation commands and their results, and any migration or security impact. The Definition of Ready, Definition of Done and the rest of the workflow are in [CONTRIBUTING.md](CONTRIBUTING.md).
