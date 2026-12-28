# Architecture

BotMesh consists of two main applications: the backend and the runner.

The **backend** is where bots are configured. It stores settings in PostgreSQL and provides the dashboard and API.

The **runner** is the process that actually starts the bots. It receives configuration from the backend, loads the required plugins and services, and connects to Telegram, MAX, or external services.

The backend and runner can run on the same machine or on separate servers.

## How the components communicate

```mermaid
flowchart LR
    User["Administrator or user"] -->|opens in a browser| Nginx["Nginx web server"]
    Nginx --> Backend["Django backend"]
    Backend --> Database[("PostgreSQL database")]

    Runner["Bot runner"] -->|requests configuration through HTTPS API| Nginx
    Runner -->|receives and sends messages| Messengers["Telegram and MAX"]
    Runner -->|requests additional data| Services["External services"]
```

In a typical request:

1. An administrator opens the dashboard through Nginx.
2. Django reads or updates the bot configuration in PostgreSQL.
3. The runner requests its assigned bots from the backend API.
4. The runner starts enabled bots and connects them to the selected messenger.
5. Plugins may use external services, for example an employee directory.

## Backend responsibilities

The backend stores:

- bots and their messenger settings;
- available and installed plugins;
- services used by plugins;
- actions that connect commands or events to plugin handlers;
- users and their access to bots;
- registered runners and their API keys.

The backend does not connect directly to Telegram or MAX and does not execute plugin code.

## Runner responsibilities

The runner contains the executable Python code for adapters, plugins, and services. It:

- authenticates with the backend using its runner API key;
- reports which plugins and services it supports;
- downloads configuration for bots assigned to it;
- starts and stops bot instances;
- handles messenger updates;
- calls external services when a plugin needs them.

The backend stores bot tokens and provides them to the assigned runner. In a split deployment, credentials read from the runner environment, such as the Google service-account JSON, can stay on the runner server.

## Contract validation

The backend stores a description of the configuration expected by each plugin and service. The runner creates the same description from its Python models when it starts.

The runner sends its contracts with each configuration poll. The backend checks the configuration schemas, plugin dependencies, and action contracts for the components enabled on each assigned bot.

If a bot's configuration requires an incompatible component, the runner leaves any working instance on its previous version. Other assigned bots continue to start and update. The dashboard shows which version and components were rejected.

## Running on separate servers

The backend server normally contains:

- PostgreSQL;
- Django with Gunicorn;
- Nginx.

The runner server only needs the runner application and its local secrets. It does not need direct access to the backend database or filesystem.

In a split deployment the runner connects to the backend API. Use HTTPS for internet-facing connections. The bundled Nginx configuration serves HTTP and needs a TLS configuration or an HTTPS proxy for that deployment:

```text
Runner server  ── HTTPS API ──>  Backend server
```

Each runner has its own API key. Each bot also receives a separate backend-generated key for bot-specific API requests.

## Recommended update order

When updating a distributed installation:

1. Update the backend.
2. Apply Django migrations.
3. Run `sync_builtin_catalog`.
4. Confirm that the backend is working.
5. Update and restart runners one at a time.
6. Check the applied versions and compatibility messages in the dashboard.

Updating in this order ensures that the backend understands the configuration expected by the new runner before it connects.
