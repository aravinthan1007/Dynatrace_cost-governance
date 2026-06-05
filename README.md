# Clarity

Clarity is a full-stack hackathon app for the Dynatrace track of the Google Cloud Rapid Agent Hackathon. It turns Dynatrace observability data into two agent-led workflows:

- `Estimate mode`: forecast the observability footprint of a new application before it is onboarded.
- `Optimize mode`: inspect Dynatrace usage, surface expensive or low-value telemetry, and trigger follow-up actions like Slack notifications or GitHub PRs.

## What is in this repo

- `clarity_app/agent.py`: ADK root agent definition.
- `clarity_app/fast_api_app.py`: web app and JSON APIs.
- `clarity_app/estimation.py`: pre-onboarding consumption forecasting.
- `clarity_app/optimize.py`: Dynatrace MCP-backed optimization workflow.
- `clarity_app/actions.py`: Slack and GitHub actions.
- `static/`: single-page web UI.

## Local run

1. Create a `.env` file from `.env.example`.
2. Install dependencies:

```bash
pip install -e .
```

3. Start the app:

```bash
uvicorn clarity_app.fast_api_app:app --reload
```

4. Open `http://127.0.0.1:8000`.

## Required services

- Dynatrace MCP server via `npx @dynatrace-oss/dynatrace-mcp-server`
- Gemini via Google AI Studio or Vertex AI
- Optional Slack webhook and GitHub token for action tools

## Notes

- If no Dynatrace environment is configured or a DQL query cannot be validated in the tenant, the optimize flow falls back to demo-safe findings and keeps the UI usable.
- If Slack or GitHub credentials are not present, action tools return a `dry-run` status instead of failing the workflow.

## Cloud Run

```bash
gcloud run deploy clarity \
  --source . \
  --region us-central1 \
  --allow-unauthenticated
```
