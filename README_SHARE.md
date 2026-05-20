# Shared / Sanitized Repository

This repository is a sanitized code snapshot of the MX data / chip-monitoring project.

## What was removed

- Runtime user database and sessions (`auth_store.json`).
- Admin token config (`auth_admin_config.json`).
- Real market snapshot/cache files, CSV outputs, K-line cache, and generated dashboard data.
- Real generated HTML pages that embed business data.
- Real server IP/domain and OTA source URLs.
- Real Feishu webhook URL.
- Real licensed market-data provider endpoints, provider SDK calls, and API keys.
- Local absolute workspace paths.

## What remains

- Python backend and sanitized/stubbed data build scripts.
- Auth, licensing, device binding, admin page code.
- iOS shell project source.
- Example config files.
- Deployment/operations notes with placeholder domains.

## Required local config

Create these files locally, do not commit them:

```json
// auth_admin_config.json
{
  "admin_token": "replace-with-a-long-random-secret"
}
```

```json
// app_update_config.json
{
  "enabled": false,
  "min_version": "0.0.0",
  "latest_version": "0.0.0",
  "force": false,
  "message": "",
  "repo_url": ""
}
```

Environment variables:

- `STOCK_SCREEN_API_URL`: optional placeholder for your own stock-screening data adapter.
- `MX_ADMIN_TOKEN`: optional admin API token.
- `FEISHU_WEBHOOK_URL`: optional alert webhook.
- `APP_REMOTE_URL`: iOS shell remote page URL.

## Safety note

This repository intentionally has no Git history from the private production repository.
If you add production configs or generated data later, keep them ignored.

