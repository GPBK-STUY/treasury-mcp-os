# TreasuryOS: small-business loan readiness & cash-flow tools

Free tools that answer what small businesses ask before they talk to a bank: **Am I ready for a loan? Will we run short of cash? What will a lender see on our credit?** Use the free web app, or connect the MCP server to Claude, Cursor or any MCP-compatible agent. Built by a small-business banker.

Pick your door.

---

<!-- mcp-name: io.github.GPBK-STUY/treasury-mcp-os -->

## For AI Agents

TreasuryOS is an **MCP server** with 11 tools for small-business loan readiness, cash flow and credit. Free, no API key, works offline on a bundled demo company. Agents: start with **[AGENTS.md](AGENTS.md)**.

**Questions it answers:**
- Am I ready for a business loan (SBA, term loan, line of credit)? How much could I borrow?
- Will we run short of cash in the next 30/60/90 days? Can we make payroll?
- What will a lender see on my personal and business credit reports?
- Are we at risk of breaking our loan covenants?
- Is our working capital healthy? Why are we always short on cash?
- Is extra cash sitting idle that could earn interest?
- Which supplier bills are worth paying early for the discount?
- How exposed are we to currency swings on foreign-currency bills?

[![Run on Replit](https://replit.com/badge/github/GPBK-STUY/treasury-mcp-os)](https://replit.com/github/GPBK-STUY/treasury-mcp-os)

**Add to any MCP client** (Claude Desktop, Cursor, Windsurf, etc.), no clone needed:
```json
{
  "mcpServers": {
    "treasury-os": {
      "command": "uvx",
      "args": ["treasury-mcp-os"]
    }
  }
}
```

Claude Code: `claude mcp add treasury-os -- uvx treasury-mcp-os`

Out of the box it analyzes a bundled demo company. To analyze a real business, agents call `get_data_format` and pass that business's data straight into any tool's `data` argument (CSV text or row objects). It's used for that call only and never stored. You can also set `TREASURY_DATA_DIR=/path/to/csvs`.

**Remote / HTTP** (Replit, cloud hosts): `MCP_TRANSPORT=streamable-http PORT=8000 python server.py` → `http://<host>:8000/mcp`

Claude Code and VS Code pick up the server automatically from `.mcp.json` and `.vscode/mcp.json` when you open the repo.

`score_loan_readiness` works straight from a conversation: pass the figures an owner mentions (`fico_score`, `credit_card_utilization_pct`, `years_in_business`, `cash_on_hand`, `existing_loan_status`, …) and it scores them, flagged as self-reported. To host it for Claude, ChatGPT and Gemini custom connectors, see [HOSTING.md](HOSTING.md); directory listing steps are in [SUBMISSION.md](SUBMISSION.md).

**Guides for business owners:** [gpbk-stuy.github.io/treasury-mcp-os](https://gpbk-stuy.github.io/treasury-mcp-os/)

---

## For Business Owners

**Find out if you're ready for a business loan — free, in 5 minutes.**

Upload your bank statements and credit reports. Get a 0-100 readiness score, see what's hurting you, learn what to fix, find out which loans you qualify for, and get a checklist of what to bring to the bank.

No account needed. No cost. No sales pitch.

**[Try it now →](https://treasury-mcp-os-hrxsrpycxbotvmejybhmvy.streamlit.app/)**

**What you get:**
- A readiness score based on the same things a bank looks at
- What's helping and what's hurting — in plain English
- Which loans fit your profile (SBA, line of credit, equipment financing, etc.)
- A prioritized list of what to fix before you apply
- A checklist of what to bring to the banker meeting

**How to use it:**
1. Click the link above
2. Hit **"See a Demo Score"** to see how it works
3. Switch to **"Upload My Files"** in the sidebar
4. Drop in your bank statements, credit reports, or financial docs
5. See your score and game plan

---

## For Bankers & Relationship Managers

**A portfolio dashboard that does the prep work for you.**

Search clients, pull up profiles, see financing readiness across your book. The same scoring engine, built for the RM workflow — one search bar to get the full picture on any client.

**[Open RM Dashboard →](https://treasury-os-rm.streamlit.app/)**

**What you get:**
- Portfolio view with search across all clients
- Client profiles with credit, cash, covenants, and readiness score
- 9 analysis tools: cash position, forecast, working capital, credit assessment, covenant monitoring, FX exposure, idle cash, payment optimization
- MCP server integration with Claude Desktop for AI-powered analysis

**Quick start (Claude Desktop):**
```bash
git clone https://github.com/GPBK-STUY/treasury-mcp-os.git ~/Desktop/treasury-mcp-os
bash ~/Desktop/treasury-mcp-os/setup.sh
```

See [QUICKSTART.md](QUICKSTART.md) for full setup.

---

## How It's Built

One analysis engine powers everything. Three apps serve different audiences.

| App | Who it's for | Live link | File |
|-----|-------------|-----------|------|
| Credit Analysis | Business owners | [Launch](https://treasury-mcp-os-hrxsrpycxbotvmejybhmvy.streamlit.app/) | `smb_app.py` |
| RM Dashboard | Bank RMs | [Launch](https://treasury-os-rm.streamlit.app/) | `rm_dashboard.py` |
| Full Dashboard | Power users | [Launch](https://treasury-mcp-os-hrxsrpycxbotvmejybhmvy.streamlit.app/) | `app.py` |

### The Scoring Engine

Six categories, each scored 0-100:

| Category | What It Measures |
|----------|-----------------|
| Personal Credit | FICO, credit card usage, payment history, inquiries |
| Business Credit | Paydex, years in business, vendor payment speed, liens |
| Cash Position | Total cash, account count, 90-day forecast |
| Working Capital | Current ratio, collection speed, cash cycle, runway |
| Existing Debt | Covenant compliance, breaches, warnings |
| Documentation | Which key documents have been uploaded |

### Analysis Tools (9)

```
Cash Position Aggregator    Credit Report Parser
Idle Cash Scanner           Credit Position Assessor
Cash Flow Forecaster        Covenant Monitor
Working Capital Analyzer    FX Exposure Scanner
Payment Optimizer
```

### File Upload

Accepts CSV, Excel (.xlsx), Word (.docx), and PDF. Auto-detects content type by scanning column headers and maps to the right data format.

### Run Locally

```bash
git clone https://github.com/GPBK-STUY/treasury-mcp-os.git
cd treasury-mcp-os
pip install -r requirements.txt
streamlit run smb_app.py        # Business owner app
streamlit run rm_dashboard.py   # RM dashboard
streamlit run app.py            # Full dashboard
```

### File Structure

```
treasury-mcp-os/
├── smb_app.py             ← Credit Analysis (business owner app)
├── rm_dashboard.py        ← RM portfolio dashboard
├── app.py                 ← Full dashboard (all 11 pages)
├── server.py              ← MCP server for Claude Desktop
├── tools/                 ← Shared analysis engine (incl. readiness.py, the loan readiness score)
├── sample_data/           ← Demo data (Apex Manufacturing Corp)
├── portfolio_data/        ← Multi-client data for RM dashboard
└── setup.sh               ← One-command Claude Desktop installer
```

---

## About

Built by [Grant Page](mailto:gpage2771@gmail.com) — 5 years in commercial banking, now building the tools that should have existed the whole time.

## License

MIT
