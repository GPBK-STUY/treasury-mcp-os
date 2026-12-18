# Directory submission kit: Claude, ChatGPT, Gemini

Everything needed to list TreasuryOS where business owners ask AI assistants about loans.
Requirements below were checked against each platform's published guidance in December 2026; re-check
before submitting, as they change.

## 0. Before any submission

- [ ] **Employer check.** Confirm with your employer that publishing a free lending-readiness tool is an
      approved outside activity. Listings put your name next to public loan guidance.
- [ ] **A domain you own** (for example `treasuryos.app`). ChatGPT and Google both verify that you own the
      domain the MCP server runs on, and Anthropic expects the server domain to match the service. Point
      `api.<domain>` at the hosted server and, optionally, the apex at the GitHub Pages site.
- [ ] **Hosted server live** over HTTPS. See `HOSTING.md`. Endpoint: `https://api.<domain>/mcp`
- [ ] **Public docs and privacy policy live:** https://gpbk-stuy.github.io/treasury-mcp-os/ and `/privacy.html`
- [ ] **Support contact:** a dedicated email address (ChatGPT requires accurate support contact details).
      GitHub issues: https://github.com/GPBK-STUY/treasury-mcp-os/issues
- [ ] **Add the hosted URL to `server.json`** as a `remotes` entry and release, so the MCP Registry lists it.

## 1. Listing copy (reuse everywhere)

**Name:** TreasuryOS
**Short description (under 100 characters):** Free small-business loan readiness score: what banks check, what to fix, which loans fit.
**Category:** Finance / Business
**Authentication:** None. No account or sign-up; tools are read-only and store nothing.

**Long description:**
TreasuryOS shows small business owners how a bank will judge a loan application, before they apply.
Tell your assistant a few numbers (credit score, years in business, cash on hand) and get a 0-100
readiness score across six areas lenders check: personal credit, business credit, cash, working capital,
existing debt and documentation. It explains what's helping and hurting, lists the top fixes in order,
matches loan types that fit (bank line of credit, SBA 7(a), SBA microloan, equipment, invoice and term
loans) and gives the document checklist to bring to the bank. Owners who share statements or credit
report details get a fuller analysis, including a cash-flow forecast and loan covenant checks. Built by
a small-business banker. Results are educational estimates, not lending decisions. Not affiliated with
any lender or the SBA.

**Example prompts:**
1. Am I ready for an SBA loan? My credit is about 700, we've been open 3 years and have $40,000 in the bank.
2. What should I fix before applying for a business line of credit? Credit 650, cards about 70% used, 8 months in business.
3. Which business loans could I qualify for? 9 years in business, credit 760, $650,000 cash across 3 accounts, current on our loans.
4. Here are my last 6 months of transactions. Will we run short of cash in the next 90 days?
5. What documents do I need to bring to the bank for a business loan?

**Tools:** 11, all read-only (`readOnlyHint: true`, `destructiveHint: false`, `openWorldHint: false`),
each with a title. Lead tool: `score_loan_readiness`.

## 2. Claude: Connectors Directory

- [ ] Paid Claude plan (submissions require one).
- [ ] Test first: Settings > Connectors > Add custom connector > `https://api.<domain>/mcp`. Run every
      tool once, and run the server through the MCP Inspector.
- [ ] Submit: https://claude.ai/directory/manage > **Submit new** > **MCP connector**. Use the listing copy
      above, docs URL, privacy URL and support contact. No test credentials are needed (no auth); say so.
- [ ] Already handled: tool titles and read-only annotations, narrow descriptions, actionable errors,
      no money movement, no collection beyond what each tool needs.

## 3. ChatGPT: app directory

- [ ] Verify your identity (individual) in the OpenAI Platform Dashboard.
- [ ] Test in ChatGPT **Developer Mode** with the hosted URL.
- [ ] Submit via the **plugin submission portal** (apps are now published as plugins): public MCP server
      URL, domain verification, "no authentication", privacy policy URL, support contact, listing copy,
      example prompts, country availability (start with the U.S.).
- [ ] Listing rules to respect: name without "MCP"/"Plugin", no comparisons or unverifiable claims,
      no pricing language, no ads or upsells.

## 4. Gemini and Google Search: Connected Apps Platform

- [ ] Apply for the Connected Apps Platform preview (U.S. developers):
      https://developers.google.com/connected-apps
- [ ] In the **Google Connected Console**: register the app, enter the MCP endpoint, verify domain
      ownership, add brand assets and testers, test in Gemini Developer Mode, then submit.
- [ ] Choose destinations: **Google Search and the Gemini app** (Search is where "how do I get a business
      loan" questions happen).
- [ ] Meanwhile, Gemini users with Spark can add the hosted URL themselves as a custom app.

## 5. After listing

- Watch referrers on GitHub, the free app's traffic, and PyPI downloads.
- Keep the guides' facts current (SBA rules changed several times in 2026) and update "Last reviewed".
