# MyAIBuddy (aiagent) — inside the docker umbrella

Everything Docker-related for the AI-agent app lives here. The **application
source stays where it is** in `/var/www/html/my-ai-apps/my-buddy-app` (`apps/`, `packages/`,
`node_modules/`, `package.json`, `pnpm-*.yaml`, `requirements.txt`); this folder
holds only the Docker assets, and `../docker-compose.yml` maps the two together.

## Services

| Compose service     | Container         | Image                     | Host port |
|---------------------|-------------------|---------------------------|-----------|
| `aiagent-db`        | `aiagent-db`      | `pgvector/pgvector:pg16`  | 5433      |
| `aiagent-backend`   | `aiagent-backend` | `aiagent-backend:latest`  | 8000      |
| `aiagent-frontend`  | `aiagent-frontend`| `aiagent-frontend:latest` | 8080      |

- Web UI — <http://localhost:8080>
- API / Swagger — <http://localhost:8000/docs> (also proxied at `http://localhost:8080/api/…`)
- PostgreSQL 16 + pgvector — `localhost:5433`

## Commands

```bash
cd ..                                # the stack root
docker compose up -d aiagent-db aiagent-backend aiagent-frontend
docker compose logs -f aiagent-backend
docker compose build aiagent-backend aiagent-frontend   # after source changes
docker compose down                                  # stops everything
```

The images build with the app repo as context and this folder as an extra build
context, so nginx configs and the entrypoint are read from here:

```yaml
build:
  context: /var/www/html/my-ai-apps/my-buddy-app
  dockerfile: /var/www/html/docker/aiagent/Dockerfile
  target: backend
  additional_contexts:
    aiagent: /var/www/html/docker/aiagent
```

## Configuration

`.env` in this folder is loaded into the backend/frontend via `env_file`
(API keys, JWT settings, RAG parameters). The root `.env` only carries the few
values compose itself must interpolate:

```ini
AIAGENT_POSTGRES_DB=myaibuddy
AIAGENT_POSTGRES_USER=myaibuddy
AIAGENT_POSTGRES_PASSWORD=myaibuddy_dev
AIAGENT_DB_PORT=5433
AIAGENT_BACKEND_PORT=8000
AIAGENT_FRONTEND_PORT=8080
```

The backend entrypoint waits for `aiagent-db`, runs `alembic upgrade head` and
re-seeds roles/permissions on every start.

## Database backup / restore

`postgres/data/` is owned by the container user (uid 999), so the host cannot
read it — always dump through the container.

```bash
./db/backup.sh                            # newest dump + .sql into db/backups/
./db/restore.sh                           # restore the newest dump (destructive)
./db/restore.sh myaibuddy_20260929.dump   # restore a specific one
```

`db/init.sql` creates the `vector` extension on first init; the dump also
contains it, so a restored database keeps pgvector working.

## Note

`docker-compose.original.yml` is the app's previous standalone compose file, kept
only for reference — the live definition is in `../docker-compose.yml`.
