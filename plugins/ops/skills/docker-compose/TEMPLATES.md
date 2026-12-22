# Deploy templates

Starting shapes for the rules in [SKILL.md](SKILL.md). Names, versions, ports and paths are placeholders (`myapp`, `engine`); the project sets the real ones. Check flags against the installed Docker version before relying on them.

## `/etc/docker/daemon.json` (bootstrap step 5)

```json
{
  "live-restore": true,
  "log-driver": "local",
  "log-opts": { "max-size": "20m", "max-file": "5" }
}
```

Apply with `systemctl restart docker` on a fresh host. Existing containers keep their old log settings until they are re-created.

## `deploy/targets/server.env.example`

```sh
# Deploy settings
DOCKER_CONTEXT=server
SSH_TARGET=myapp-server        # an alias in ~/.ssh/config: host, user, key (10.3)
API_PORT=8000                  # published on 127.0.0.1 only (5.1)
WAIT_TIMEOUT=300

# Secrets: placeholders only in the .example file
ENGINE_LOGIN=
ENGINE_PASSWORD=
```

`local.env.example` is the same with `DOCKER_CONTEXT=default` and no `SSH_TARGET`. The real `deploy/targets/*.env` files are git-ignored and `chmod 600` (5.4).

## `compose.yaml`: an app and a single-instance service

```yaml
name: myapp

x-service: &service
  restart: unless-stopped
  init: true
  environment: &env
    TZ: UTC

services:
  engine:                                # single instance, slow to start (section 4)
    <<: *service
    image: myapp-engine:current          # 1.4: deploy.sh moves `current`
    build:
      context: ./engine
      tags: [myapp-engine:${ENGINE_TAG:-dev}]
    container_name: myapp-engine         # 4.1: a second copy can't start
    environment:
      <<: *env
      ENGINE_LOGIN: ${ENGINE_LOGIN:?}
      ENGINE_PASSWORD: ${ENGINE_PASSWORD:?}
    volumes:
      - engine-state:/config             # 4.3
    stop_grace_period: 60s
    healthcheck:                         # checks the engine itself, not the bridge in front of it (3.3)
      test: ["CMD", "/app/healthcheck"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 120s
      start_interval: 5s                 # needs Docker Engine 25+

  app:
    <<: *service
    image: myapp-app:current
    build:
      context: .
      tags: [myapp-app:${APP_TAG:-dev}]
    environment:
      <<: *env
      ENGINE_URL: http://engine:9000     # 4.4: never published
    ports:
      - "127.0.0.1:${API_PORT:-8000}:8000"
    volumes:
      - db:/data/db
    depends_on:
      engine: { condition: service_healthy, restart: true }
    stop_grace_period: 30s
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request,sys; sys.exit(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=5).status != 200)"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 30s
      start_interval: 2s

volumes:
  engine-state:
  db:
```

The slim Python image has no `curl`, hence the Python one-liner. A worker that runs the same code copies the `app` shape with another `command:`.

## `Dockerfile`: Python service with uv

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:<pinned-version> /uv /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=0 UV_NO_DEV=1
WORKDIR /app
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project --no-editable
COPY . /app
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-editable

FROM python:3.12-slim
RUN useradd --system --uid 10001 --create-home app \
 && mkdir -p /data/db && chown app:app /data/db
COPY --from=builder --chown=app:app /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER app
CMD ["uvicorn", "myapp.entrypoints.api:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "20"]
```

A web UI adds a Node build stage and copies its static output into the final stage. `--host 0.0.0.0` is inside the container; exposure is set by `ports:` (5.1). Named volumes mounted under `/data` must be writable by uid 10001, hence the `chown` in the final stage: a new named volume takes the owner of the folder it is mounted on.

## `deploy.sh`

Steps 1–6 of the skill for the `app` service. A second image tagged by its folder's tree hash (1.4) repeats the image step with `git rev-parse --short HEAD:engine` and `ENGINE_TAG`.

```bash
#!/usr/bin/env bash
# deploy.sh <target>: build or reuse the image, start, wait for health, prune.
set -euo pipefail
cd "$(dirname "$0")"
PROJECT=myapp                                     # compose.yaml `name:`
target=${1:?usage: deploy.sh <target>}
env_file=deploy/targets/$target.env
[[ -f $env_file ]] || { echo "no target file: $env_file" >&2; exit 1; }

get() { sed -n "s/^$1=//p" "$env_file" | tail -n 1; }   # KEY=VALUE lines; never `source` it (7.4)
ctx=$(get DOCKER_CONTEXT)
run() { printf '+ %s\n' "$*" >&2; "$@"; }
d() { run docker --context "$ctx" "$@"; }
dc() { d compose --env-file "$env_file" "$@"; }

# 1. Preflight
tag=$(git rev-parse --short HEAD)
if [[ -n $(git status --porcelain) ]]; then
  [[ $target == local ]] || { echo "refusing: the git tree has changes" >&2; exit 1; }
  tag=$tag-dirty
  echo "dirty tree: tagging $tag" >&2
fi
if [[ $ctx != default ]] && ! docker context inspect "$ctx" >/dev/null 2>&1; then
  d context create "$ctx" --docker "host=ssh://$(get SSH_TARGET)"
fi
d info >/dev/null
dc config --quiet                                 # a missing ${VAR:?} stops here; never print config (5.5)
current_id=$(docker --context "$ctx" image inspect -f '{{.Id}}' "$PROJECT-app:current" 2>/dev/null | cut -c8-19 || true)
prev=$(docker --context "$ctx" image ls "$PROJECT-app" --format '{{.Tag}} {{.ID}}' |
  awk -v id="$current_id" '$2 == id && $1 != "current" { print $1; exit }')

# 2. Images: reuse a clean tag already on the target, else build it
if [[ $tag != *-dirty ]] && docker --context "$ctx" image inspect "$PROJECT-app:$tag" >/dev/null 2>&1; then
  d tag "$PROJECT-app:$tag" "$PROJECT-app:current"
else
  APP_TAG=$tag dc build app
fi

# 3. Start, and 4. on failure
wait_timeout=$(get WAIT_TIMEOUT)
if ! dc up -d --remove-orphans --wait --wait-timeout "${wait_timeout:-300}"; then
  dc ps
  dc logs --tail 100
  echo "deploy failed; roll back with: ./deploy.sh $target --ref ${prev:-<last good sha>}" >&2
  exit 1
fi

# 5. Prune: keep the newest 3 tags; a tag a container uses can't be removed
docker --context "$ctx" image ls "$PROJECT-app" --format '{{.Tag}}' | { grep -vx current || true; } | tail -n +4 |
  while read -r old; do d image rm "$PROJECT-app:$old" >/dev/null || true; done
d image prune -f --filter "label=com.docker.compose.project=$PROJECT" >/dev/null   # compose labels what it builds

# 6. Status
./status.sh "$target"
```

`docker image ls` lists newest first. `--ref <sha>` rollback (8.3) adds a `git worktree` checkout of that SHA before step 2 and runs the rest from it.

## Backup job (6.3, 6.4)

```bash
# runs daily from a systemd timer or cron on the server, as root
docker exec myapp-app-1 python -c "import sqlite3; s=sqlite3.connect('/data/db/app.db'); d=sqlite3.connect('/data/db/backup.db'); s.backup(d); d.close()"
v=/var/lib/docker/volumes
restic backup "$v/myapp_db/_data/backup.db"
restic forget --keep-daily 7 --keep-weekly 4 --keep-monthly 6 --prune
```

Python's `sqlite3.Connection.backup` does what the `sqlite3` CLI's `.backup` does, and the slim image has no CLI. Restic reads the volumes from the host, so the job runs as root. `RESTIC_REPOSITORY` and `RESTIC_PASSWORD` come from a root-only file the timer loads.
