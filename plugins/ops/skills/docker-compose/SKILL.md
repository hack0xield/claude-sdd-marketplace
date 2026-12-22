---
name: docker-compose
description: How to deploy services to your own hosts with Docker Compose over SSH Docker contexts, with no registry and no Kubernetes, and keep them running unattended — compose files, Dockerfiles, deploy.sh, status.sh, logs.sh, stop.sh and run.sh, target files, git-SHA image tags, health checks, restart and log settings, single-instance stateful services, secrets, ports and firewall, backups, rollback and the server bootstrap script. Use when writing or changing any of these, when planning a deploy, when a deploy fails, or when a service on a target is down, restart-looping or filling the disk. Overrides generic Kubernetes, Swarm, registry or CI/CD deploy advice in a project that deploys this way.
---

# Deploy with Docker Compose and keep it running

One command per target, targets are files, Docker contexts over SSH, no registry. This skill says how to build that so it stays up unattended. Rules marked **[P]** are proposals: the project may decide otherwise, and its decision wins. Copy-ready shapes: [TEMPLATES.md](TEMPLATES.md).

Read the project's `CLAUDE.md` first. It names the targets, the services, which of them is a singleton (section 3) and anything it does differently from this skill.

## 1. Model

- **1.1** Each deployable project has one `compose.yaml` with a fixed `name:`, used by every target. Targets differ only in `deploy/targets/<target>.env`, plus an optional `compose.<target>.yaml` override when a value can't be a variable.
- **1.2** The scripts sit in the project root: `deploy.sh`, `status.sh`, `logs.sh`, `stop.sh` and `run.sh` (7.5), each taking `<target>`. They pick the Docker context from the target file and run `docker --context <ctx> compose ...`. Nothing runs by hand on the server except the bootstrap script (section 6).
- **1.3** `local` uses the `default` context. Any other target uses an SSH context (`docker context create <target> --docker host=ssh://<user>@<host>`); `deploy.sh` creates it when it's missing.
- **1.4** Images build on the target's daemon through the context. The app image is tagged with the git short SHA (`<project>-app:<sha>`). A service that is slow to restart and built from its own folder is tagged with that folder's tree hash (`git rev-parse --short HEAD:<folder>`), so a commit that doesn't touch the folder never restarts it. Services run a `current` tag that `deploy.sh` moves to the deployed one; `build.tags` adds the versioned tag. Old images stay on the host for rollback without a registry.
- **1.5** Everyday development runs outside Docker (`uv run`, `npm run dev`). `./deploy.sh local` checks the real image and compose file before a server deploy.

## 2. deploy.sh steps

1. **Preflight.** The target file exists. The git tree is clean; otherwise refuse on any target but `local`, which tags `<tag>-dirty` and says so. The context reaches the daemon (`docker --context <ctx> info`). A compose command reads the target file, so a missing variable stops the deploy before any image moves. A real target file lags its `.env.example`, and a service started with an empty new variable restart-loops: before deploying a service that needs a new variable, diff the target file's keys against the example.
2. **Images.** A clean tag already on the target is reused with `docker tag <repo>:<tag> <repo>:current`; a missing or dirty one is built with `compose build <service>` and its tag variable set. `up` runs without those variables, so an unchanged service keeps its container. `up` doesn't recreate a container when only `build:` (args, tags) changes, and a fully cached `compose build` gives the same image ID, so a service keeps running when its `-dirty` tag is rebuilt unchanged.
3. **Start.** `compose up -d --remove-orphans --wait --wait-timeout <s>`. `--wait` blocks until every service with a health check is healthy, so a broken release fails the deploy instead of passing it. `--remove-orphans` never removes a container whose profile is now off; `compose rm -s -f <service>` does.
4. **On failure.** Print `compose ps`, the last 100 log lines of each unhealthy service, and the rollback command with the SHA from step 1 (8.3). Exit non-zero.
5. **On success.** Prune this project's images, keeping the last 3 tags of each and never one a container uses, plus the project's untagged leftovers. The running image's tag is the deployed one, so no state file is needed.
6. **Status.** Print the same output as `status.sh`.

## 3. Keep it running

- **3.1** Every long-running service: `restart: unless-stopped`, `init: true`, exec-form `CMD`, a `healthcheck`. One-off jobs (migrations, backups): `restart: "no"`.
- **3.2** Docker never restarts a container just because it is unhealthy; restart policies act only on exit. So a process that can't do its job must exit, and the policy restarts it: a client exits when it loses its upstream for good, the app exits when its database can't open. Add an `autoheal` container only if a real hang shows up that the process can't detect itself.
- **3.3** Health checks test the job, not the process: the app calls its own health endpoint; a service fronted by a bridge or proxy is checked directly, not through the bridge, so a bridge bug can't mark a working service unhealthy. Give a slow starter a long `start_period` with a short `start_interval`.
- **3.4** `depends_on: { <dep>: { condition: service_healthy, restart: true } }` on services that need another one, so they start after it and restart with it. Code still retries the dependency on its own: after startup, `depends_on` no longer protects anything.
- **3.5** `stop_grace_period` is longer than the slowest clean shutdown, and the code handles SIGTERM. A service that flushes state to disk gets a generous one (60 s).
- **3.6** The host survives reboots and Docker upgrades: `systemctl enable docker`; `/etc/docker/daemon.json` sets `"live-restore": true` and the `local` log driver with size limits ([TEMPLATES.md](TEMPLATES.md)). The default `json-file` driver never rotates and fills the disk. Log settings apply only to containers created after the change.
- **3.7** Containers run in UTC (`TZ=UTC`), and the host syncs its clock (`timedatectl` shows `System clock synchronized: yes`). Show local time only at the edges (UI, CLI output).
- **3.8** Logs go to stdout and stderr, as JSON lines where the app controls the format; Docker keeps them. No log files inside containers.

## 4. Single-instance stateful services

Some services must never run twice and are slow to start: a desktop app under Xvfb or Wine, a licensed engine, a browser session, a terminal holding one login.

- **4.1** One copy, never scaled: no `replicas` or `--scale`. Set `container_name` so a second copy can't start, on any target or in any test.
- **4.2** Several processes inside it run under one supervisor (`supervisord` or `s6-overlay`), which restarts any of them that exits. When the supervisor gives up, the container exits and Docker restarts it (3.2).
- **4.3** Its state (prefix, profile, data folder, login session) lives in a named volume, so a restart doesn't reinstall or log in again from scratch.
- **4.4** Its API port stays on the compose network: other services reach it as `<service>:<port>`. It is never published. A VNC or debug port is published on `127.0.0.1` only and reached through an SSH tunnel.
- **4.5** Credentials come from the target file. When the account type matters (a demo account, a sandbox key), the health check reports it, so a wrong login shows up as unhealthy before anything uses it.

## 5. Network, ports and secrets

- **5.1** Published ports bind to `127.0.0.1` (`"127.0.0.1:8000:8000"`). Docker writes its own iptables rules, so a port published on `0.0.0.0` is open to the internet even when ufw says it is blocked.
- **5.2** **[P]** Reach a server's private API or UI through an SSH tunnel (`ssh -L 8000:127.0.0.1:8000 <alias>`) or a private network such as Tailscale. Public access goes through a reverse proxy with HTTPS (Caddy), and the project decides what stays private.
- **5.3** Test exposure from another machine (`nc -zv <public-ip> <port>`), never from the server itself.
- **5.4** The target file is `chmod 600` and git-ignored. Each service gets only its own variables, listed in `environment:` with `${VAR:?}` so a missing one stops the deploy. Never pass the whole target file to a container with `env_file:`: it also holds SSH settings and other services' secrets.
- **5.5** Never print `docker compose config` output in scripts or logs: it shows every secret with its value.

## 6. Data and backups

- **6.1** Persistent data lives in named volumes, never inside an image or in bind mounts to paths on the dev machine. Through an SSH context, a bind-mount path refers to the server's disk, not the laptop's. Compose without Swarm also turns a `configs:` or `secrets:` `file:` into a bind mount, which fails with `bind source path does not exist` on the server, after `up` may already have stopped other services. Bake such files into an image instead (`dockerfile_inline`, or a build context with its own `.dockerignore`).
- **6.2** Never run `compose down -v`, `docker volume prune` or `docker system prune --volumes` on a target. `stop.sh` runs `compose stop` (or `down` without `-v`).
- **6.3** **[P]** Back up SQLite with its online backup API (`sqlite3 <db> ".backup <file>"`, `VACUUM INTO`, or Python's `Connection.backup`), run inside the container on a schedule; never copy the live file. Back up other data as files. Back up caches too when their source may stop serving old data.
- **6.4** **[P]** A daily `restic` job keeps snapshots in a repository; start with one on the server's own disk outside the Docker volumes, and move it off-server by changing only the repository setting in the target file. A backup counts only once a restore has been tried into a scratch folder. When restoring SQLite, delete any stale `-wal` and `-shm` files next to the database first.
- **6.5** `status.sh` shows disk use of each volume and of `/`; alerting builds on it.

## 7. Ops scripts

- **7.1** `status.sh <target>`: the deployed SHA (the image tag), `compose ps` with health, the health endpoint's body, the last restart time of each container, and disk use.
- **7.2** `logs.sh <target> [service] [--since 1h]`: `compose logs -f --tail 200`.
- **7.3** `stop.sh <target>`: stops everything; data stays (6.2).
- **7.4** All the ops scripts are `bash` with `set -euo pipefail`, read the target file the same way (parse `KEY=VALUE` lines, never `source` it), and print each command before running it. Compose interpolation prefers a variable from the caller's shell over `--env-file`, so an exported variable with the same name silently overrides the target file; unset the target's keys or warn about them.
- **7.5** `run.sh <target> <command…>`: `compose run --rm app <command…>` on that target, for one-off CLI commands and jobs. SIGTERM to `run.sh` (exit 143) stops only the compose client: the `<project>-app-run-*` container keeps running, so stop it with `docker --context <ctx> stop` (find it with `ps --filter name=<project>-app-run`).

## 8. Rollback and changes to data

- **8.1** Database migrations are forward-only and backward-compatible for one release: add columns and tables first, remove them a release later. Otherwise a rollback can't run against the newer database.
- **8.2** Take a backup (6.3) before a deploy that migrates.
- **8.3** **[P]** Rollback: `./deploy.sh <target> --ref <sha>` checks out that SHA, reuses its image if it's still on the host, and runs steps 3–6. It never restores data unless asked.

## 9. Server bootstrap

An idempotent `deploy/bootstrap.sh <target>`, run from your machine: it copies itself to the host and runs there with `sudo` over `ssh -t`. It is safe to run again.

1. The SSH user from the target file has your SSH key and is in the `docker` group; the script refuses to turn off password login when the user has no key. That group is root-equivalent, so the key is the server's real lock.
2. sshd: key login only, no root login, no passwords.
3. ufw: deny incoming, allow SSH; 80 and 443 only for public access (5.2). Use the provider's cloud firewall too if it has one: it applies before Docker's rules, so a new public port needs a rule there as well, or it never reaches the host whatever ufw says.
4. `unattended-upgrades` for security updates, with no automatic reboot. Reboot by hand at a quiet time.
5. Docker Engine and the compose plugin from Docker's apt repository, `daemon.json` (3.6), `systemctl enable --now docker`.
6. Swap of at least 2 GB if RAM is under 8 GB: heavy services spike at start.
7. Clock sync on (3.7).

## 10. Done and debugging

- **10.1** A deploy is done when `deploy.sh` exited 0 and `status.sh` shows every service healthy on that target. Work that ships to a server is done only when this holds there.
- **10.2** A service in a restart loop: `logs.sh <target> <service> --since 10m`, then `docker --context <ctx> inspect <container> --format '{{json .State.Health}}'`. Exit 137 means it was killed: either memory ran out (`dmesg` on the host) or it didn't stop within `stop_grace_period`.
- **10.3** Slow or flaky SSH contexts: add `ControlMaster auto`, `ControlPath ~/.ssh/cm-%r@%h:%p` and `ControlPersist 10m` to the host's entry in `~/.ssh/config`. The Docker CLI opens a new SSH connection for each call.
- **10.4** A build sends its context over SSH: keep `.dockerignore` tight (`.venv`, `node_modules`, `data/`, `.git`, `deploy/targets/*.env`).
- **10.5** Write down what you confirm on a real target where the project keeps such notes (an `INSIGHTS.md`, the project's docs), so the next deploy doesn't rediscover it.

## Don't

- Put Kubernetes, Swarm, a registry or CI deploys in place of this model unless the project decided to.
- Use `latest` tags for base images: pin a version, or a digest for images like `uv`.
- Edit files or run `docker` commands on the server by hand in place of a script; fix the script.
- Run a second copy of a single-instance service (section 4) anywhere, for any target or test.
