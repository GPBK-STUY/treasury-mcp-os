# Hosting TreasuryOS for Claude, ChatGPT and Gemini

Cloud AI assistants connect to MCP servers over HTTPS. This repo's `Dockerfile` runs TreasuryOS in
**hosted mode**: streamable HTTP at `/mcp`, stateless requests, no local-folder access (`data_dir` is
refused), nothing stored. `GET /health` returns `ok`; `GET /` redirects to the public site.

## Option A: Google Cloud Run (recommended)

Needs a Google Cloud project with billing turned on (light use usually stays within the free tier).

```bash
# one-time
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com

# deploy from the repo root (builds the Dockerfile in the cloud)
gcloud run deploy treasuryos \
  --source . \
  --region us-east1 \
  --allow-unauthenticated \
  --memory 512Mi --cpu 1 \
  --max-instances 3
```

The command prints a URL like `https://treasuryos-xxxxx-ue.a.run.app`. Your MCP endpoint is that URL plus `/mcp`.

## Option B: Render

New + Web Service, connect the GitHub repo, choose **Docker**, instance type Free or Starter. Render sets
`PORT` automatically. Free instances sleep when idle, so the first request after a pause is slow;
use Starter for directory listings.

## Check it

```bash
curl https://YOUR-URL/health          # -> ok
```

Then add `https://YOUR-URL/mcp` as a custom connector in Claude (Settings > Connectors), in ChatGPT
Developer Mode, and as a custom app in Gemini, and run a test question such as:
"Am I ready for an SBA loan? Credit around 700, open 3 years, $40,000 in the bank, no loans."
