# BotMesh

BotMesh is a distributed control plane and runtime for messenger bots assembled from reusable plugins.

The Django backend stores bot configuration, plugin and service settings, actions, and access rights. One or more runners execute the bots and may live on separate servers. On each configuration poll, the backend checks a runner's contracts against the enabled components of each assigned bot.

BotMesh is in early development. Its API and deployment layout may change before the first stable release.

## Features

- Central dashboard for managing bots, plugins, services, actions, and access.
- Independent runners for Telegram and MAX integrations.
- Runtime contract validation between the backend and runner.
- Per-runner and per-bot API keys.
- Local Docker Compose environment and split production deployment.
- Built-in plugin and service catalog.

## Repository layout

```text
BotMesh/
├── backend/                  # Django control plane, API, and dashboard
│   └── bot_platform/
├── runner/                   # Bot runtime, plugins, and integrations
│   └── bot_runner/
├── deploy/
│   ├── backend.compose.yml   # PostgreSQL, Django, and Nginx
│   ├── runner.compose.yml    # Standalone runner
│   └── nginx.conf.template
├── docs/
│   ├── architecture.md
│   └── getting-started.md
├── compose.yml               # Complete local environment
├── .env.example              # Backend and database settings
└── .env.runner.example       # Runner settings and secrets
```

## Quick start

### Requirements

- Docker Engine with Docker Compose v2
- Git

Clone the repository and run these commands from its root. Replace the example secrets before starting the stack.

```bash
cp .env.example .env
cp .env.runner.example .env.runner
```

Generate independent random values for `SECRET_KEY`, `DB_PASSWORD`, and `BOT_RUNNER_API_KEY`. The value of `BOT_RUNNER_API_KEY` in `.env.runner` is also supplied to the backend during local setup, allowing `ensure_runner` to register the same key.

Start the database and backend first:

```bash
docker compose -f compose.yml up -d --build db backend nginx
docker compose -f compose.yml exec backend python manage.py migrate
docker compose -f compose.yml exec backend python manage.py sync_builtin_catalog
docker compose -f compose.yml exec backend python manage.py ensure_runner --name local-runner
docker compose -f compose.yml exec backend python manage.py createsuperuser
```

Then start the runner:

```bash
docker compose -f compose.yml up -d runner
```

Open the dashboard at <http://localhost:8080/dashboard/> and sign in with the administrator account. Check service status and logs with:

```bash
docker compose -f compose.yml ps
docker compose -f compose.yml logs --tail=100 backend runner
```

For the complete setup, first-bot checklist, troubleshooting, shutdown, and update instructions, see [Getting started](docs/getting-started.md).

## Core concepts

- **PluginDefinition** describes a supported plugin, its UI schema, runtime contract, actions, and required services.
- **BotPlugin** is an installed plugin with configuration and enabled state.
- **ServiceDefinition** and **BotService** provide reusable integrations such as an employee directory.
- **BotAction** maps a command or event to an exact handler of an installed plugin.
- **BotAccess** grants users access to a selected set of bots.
- **BotRunner** identifies a remote runner and authenticates it with an API key.

See [Architecture](docs/architecture.md) for the component boundaries and deployment sequence.

## Distributed deployment

The backend server runs PostgreSQL, Django/Gunicorn, and Nginx. From the repository root, copy the environment example and configure the database password, Django secret, allowed hosts, trusted browser origins, and HTTP port.

```bash
cp .env.example .env
# Edit .env before continuing
docker compose --env-file .env -f deploy/backend.compose.yml up -d --build
docker compose --env-file .env -f deploy/backend.compose.yml exec backend python manage.py migrate
docker compose --env-file .env -f deploy/backend.compose.yml exec backend python manage.py sync_builtin_catalog
docker compose --env-file .env -f deploy/backend.compose.yml exec backend python manage.py createsuperuser
```

Create an active runner record in the Django admin. To use `ensure_runner` instead, supply the runner key to the backend command through `BOT_RUNNER_API_KEY`.

The supplied Nginx configuration listens on HTTP. For internet-facing deployments, configure TLS in Nginx or terminate it at an upstream HTTPS proxy. If you use an upstream proxy, configure Nginx to forward the original HTTPS scheme to Django.

On the runner server, copy the example. Set `BACKEND_API_URL` to the backend address with the `/api/` path and set `BOT_RUNNER_API_KEY` to the registered key before starting the container.

```bash
cp .env.runner.example .env.runner
# Edit .env.runner before continuing
docker compose -f deploy/runner.compose.yml up -d --build
```

Deploy the backend and migrations before updating runners. Runners that use per-bot contract checks can be updated one at a time while their assigned bots remain compatible.

## Configuration and secrets

Never commit `.env`, bot tokens, service-account JSON, API keys, or private keys. Example files contain placeholders only.

For split deployments, keep Google service-account credentials in the runner's environment. The local Compose stack passes the entire `.env.runner` file to the backend as well as the runner, so use development credentials there.

Pass the service-account JSON to the runner as base64:

```dotenv
BOTMESH_GOOGLE_CREDENTIALS_BASE64=base64-encoded-service-account-json
```

`people_directory_service` uses this value when `service_account_b64` is absent from backend configuration, so the credential does not need to be stored in Django.

## Tests

Backend tests use PostgreSQL:

```bash
docker compose -f compose.yml run --rm backend python manage.py test
```

Runner tests:

```bash
docker compose -f compose.yml run --rm runner python -m unittest discover -s tests -v
```

CI runs both suites and checks that Django models have matching migrations.

## Contributing and security

Read [CONTRIBUTING.md](CONTRIBUTING.md) before submitting a change. Report sensitive vulnerabilities according to [SECURITY.md](SECURITY.md); do not publish credentials or exploit details in a public issue.

## License

BotMesh is available under the [MIT License](LICENSE).
