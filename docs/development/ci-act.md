---
type: Development Note
title: Local CI With act
description: How to run the Linux test job of GitHub Actions on your own computer with act, before a push.
tags: [development]
audience: developer
---

# Local CI With `act`

The Linux test job of GitHub Actions runs on your own computer with [`act`](https://github.com/nektos/act). Use it to check the Pixi environments before a push.

## Prerequisites

- Docker Desktop running with Linux containers (WSL 2 backend on Windows).
- `act` v0.2.55 or newer installed on your PATH.
- Adequate disk space (~15 GB) for the `catthehacker/ubuntu:full-latest` base image.

## Quick Smoke Test

Run the lightweight workflow dedicated to local verification:

```bash
act workflow_dispatch \
  -W .github/workflows/pixi-act-test.yml \
  -j act-linux \
  -P ubuntu-latest=catthehacker/ubuntu:full-latest
```

The job checks out the sibling libraries, installs Pixi and runs `pixi run -e test test-smoke` under `xvfb-run`. It needs the secret `CHIMOL_DEPLOY_KEY` (`act -s CHIMOL_DEPLOY_KEY=...`); without it the job stops with a message. Use `--container-architecture linux/amd64` if Docker defaults to another platform.

## Running the Full CI Linux Job

To reproduce the Linux tests of `Pixi Tests & Quality` (`test-shards.yml` holds the steps) locally:

```bash
act workflow_dispatch \
  -W .github/workflows/test-coverage.yml \
  -j linux \
  -P ubuntu-latest=catthehacker/ubuntu:full-latest
```

Only the Linux job runs under `act`; the macOS and Windows jobs run on GitHub's machines. Pass `--artifact-server-path <path>` to persist coverage artifacts if required.

## Troubleshooting

- If Pixi installation fails due to missing build tools, re-run after `docker image prune -f` to reclaim space.
- Cached Pixi environments live under `.pixi`; remove the directory to force a clean install.
- When Docker Desktop restarts, re-run `act` so that `xvfb` gets a fresh shared-memory mount.
