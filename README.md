# mx_data

`mx_data` is a lightweight stock monitoring dashboard built around a Python updater, generated static pages, and an iOS shell wrapper.

## What is in this repo

- `serve.py`: serves the static dashboard and update APIs
- `daily_update.py`: runs the update pipeline
- `monitor_chip_v4.py`: builds the watch data and snapshots
- `build_page_v2.py`: generates `index.html`, `panel.html`, and `news.html`
- `morning_report.py`: generates the morning report page
- `mobile_shell/`: Capacitor-based iOS shell project

## Main pages

- `index.html`
- `panel.html#overview`
- `news.html`
- `morning.html`
- `mx.html`

## Local run

```powershell
python .\build_page_v2.py
python .\morning_report.py
python .\serve.py
```

Then open:

- `http://127.0.0.1:8082/`
- `http://127.0.0.1:8082/panel.html#overview`
- `http://127.0.0.1:8082/mx.html`

## Ai-Agent-Dashboard bridge

`mx.html` can reuse the existing Ai-Agent-Dashboard agent workflows instead of duplicating orchestration in this repo.

Configure the dashboard bridge with either environment variables or a local config file:

- `AGENT_DASHBOARD_BASE_URL`
- `AGENT_DASHBOARD_PUBLIC_URL`
- `AGENT_DASHBOARD_API_TOKEN`
- or copy `agent_dashboard_config.example.json` to `agent_dashboard_config.json`

Available bridge endpoints from `serve.py`:

- `GET /api/agent-dashboard-snapshot`
- `GET /api/agent-dashboard-agents`
- `POST /api/agent-dashboard-roundtable`

## iOS shell

The iOS shell loads the hosted dashboard by default:

- `https://YOUR_DOMAIN.example.com/index.html`

See `mobile_shell/README.md` for packaging details.

## Product planning docs

- `COMMERCIALIZATION_PLAN.md`: account, license, device binding, and sellable product roadmap
- `IOS_NATIVE_MIGRATION_PLAN.md`: moving from the current iOS shell to a native App experience

## AI mock trader

The mock portfolio auto-trader runs in simulation only and is split into two layers:

- `ai_mock_trader.py`: execution, position sizing, stop-loss, take-profit, and logs
- `ai_decision_config.json`: future decision-provider config for Codex or API-based ranking

Today the default decision provider is `script`, which keeps the project stable even if you change Codex accounts or switch between account mode and API mode.

Optional decision-layer environment variables:

- `AI_DECISION_PROVIDER`
- `AI_DECISION_MODEL`
- `AI_DECISION_API_BASE`
- `AI_DECISION_API_KEY`

When `AI_DECISION_PROVIDER` is not `script`, the mock trader will use the model only for candidate re-ranking and short reasons. Position sizing, stop-loss, take-profit, and trade caps still stay in the script layer.


