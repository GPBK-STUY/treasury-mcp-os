"""TreasuryOS MCP Server — small-business loan readiness, cash flow and credit tools."""
import io
import os
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Optional, Union

import pandas as pd
from pydantic import Field
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

_DIR = Path(__file__).resolve().parent
DATA_DIR = os.environ.get("TREASURY_DATA_DIR", str(_DIR / "sample_data"))
DEMO_MODE = "TREASURY_DATA_DIR" not in os.environ
# Hosted mode (public HTTP server): only data sent in the request is accepted; local folders are off.
HOSTED = os.environ.get("TREASURYOS_HOSTED") == "1"
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from tools.aggregator import get_cash_position as _get_cash_position
from tools.idle_cash import scan_idle_balances as _scan_idle_balances
from tools.forecaster import forecast_cash_position as _forecast_cash_position
from tools.working_capital import analyze_working_capital as _analyze_working_capital
from tools.payment_optimizer import optimize_payment_timing as _optimize_payment_timing
from tools.fx_scanner import scan_fx_exposure as _scan_fx_exposure
from tools.covenant_monitor import monitor_debt_covenants as _monitor_debt_covenants
from tools.credit_parser import parse_credit_report as _parse_credit_report
from tools.credit_assessor import assess_credit_position as _assess_credit_position
from tools.readiness import score_loan_readiness as _score_loan_readiness


# ── Data format: what each input file contains ─────────────────────────────
DATA_FILES = {
    "accounts": {
        "description": "One row per bank account, with its current balance.",
        "required": ["account_id", "bank_name", "account_type", "currency", "balance"],
        "optional": ["yield_rate_bps", "last_updated"],
        "allowed_values": {"account_type": ["checking", "savings", "money_market", "cd"]},
        "notes": "Balances in the account's own currency. yield_rate_bps is the current yield in basis points (125 = 1.25%). The forecast starts from checking balances only.",
        "example": {"account_id": "ACCT-001", "bank_name": "Northwind Bank", "account_type": "checking",
                    "currency": "USD", "balance": 2847500.00, "yield_rate_bps": 0, "last_updated": "2026-02-07"},
    },
    "transactions": {
        "description": "Historical cash movements; drives the cash forecast. 8+ weeks of history works best.",
        "required": ["date", "amount", "category"],
        "optional": ["account_id", "description"],
        "allowed_values": {"category": ["ar_collection", "revenue", "ap_payment", "payroll",
                                        "operating_expense", "debt_service", "tax"]},
        "notes": "date is YYYY-MM-DD. Inflows (ar_collection, revenue) are positive; every other category is an outflow and is negative.",
        "example": {"date": "2025-11-01", "account_id": "ACCT-001", "description": "AR Collection - Acme Corp",
                    "amount": 425000.00, "category": "ar_collection"},
    },
    "vendors": {
        "description": "Open payables. Drives early-payment discounts and FX exposure.",
        "required": ["vendor_name", "outstanding_amount", "due_date"],
        "optional": ["vendor_id", "currency", "payment_terms", "discount_terms"],
        "allowed_values": {},
        "notes": "due_date is YYYY-MM-DD. currency defaults to USD. discount_terms like '2/10 net 30' (2% off if paid within 10 days); leave blank if none.",
        "example": {"vendor_id": "V-001", "vendor_name": "Alcoa Raw Materials", "payment_terms": "net_30",
                    "discount_terms": "2/10 net 30", "outstanding_amount": 285000.00, "currency": "USD",
                    "due_date": "2026-02-25"},
    },
    "fx_rates": {
        "description": "Spot rates to convert foreign-currency payables to USD.",
        "required": ["currency_pair", "rate"],
        "optional": ["last_updated"],
        "allowed_values": {},
        "notes": "currency_pair like 'EUR/USD'; rate is USD per one unit of the foreign currency.",
        "example": {"currency_pair": "EUR/USD", "rate": 1.0845, "last_updated": "2026-02-07"},
    },
    "covenants": {
        "description": "Loan covenants and the latest tested values.",
        "required": ["covenant_name", "required_threshold", "current_value", "comparison"],
        "optional": ["covenant_type", "facility_name", "next_test_date"],
        "allowed_values": {"comparison": ["minimum", "maximum"],
                           "covenant_type": ["dscr", "leverage", "liquidity", "fixed_charge", "other"]},
        "notes": "comparison 'minimum' means current_value must stay at or above the threshold (e.g. DSCR); 'maximum' means at or below (e.g. leverage).",
        "example": {"covenant_name": "Debt Service Coverage Ratio", "covenant_type": "dscr",
                    "required_threshold": 1.25, "current_value": 1.42, "comparison": "minimum",
                    "facility_name": "Revolver", "next_test_date": "2026-03-31"},
    },
    "personal_credit": {
        "description": "Personal credit report summary, one row per owner/guarantor.",
        "required": ["borrower_name", "credit_score", "report_date", "total_tradelines", "open_tradelines",
                     "total_revolving_balance", "total_revolving_limit", "revolving_utilization_pct",
                     "total_installment_balance", "monthly_installment_payments"],
        "optional": ["score_model", "derogatory_marks", "collections", "public_records", "oldest_account_years",
                     "recent_inquiries_6mo", "late_payments_30d", "late_payments_60d", "late_payments_90d",
                     "payment_history_pct", "bankruptcies", "foreclosures", "tax_liens"],
        "allowed_values": {},
        "notes": "Omitted optional counts are treated as 0 (clean). Include late payments, derogatories, bankruptcies and liens whenever they are known. Never include full SSNs.",
        "example": {"borrower_name": "Jane Owner", "credit_score": 742, "score_model": "FICO 8",
                    "report_date": "2026-01-20", "total_tradelines": 14, "open_tradelines": 9,
                    "total_revolving_balance": 18500.00, "total_revolving_limit": 60000.00,
                    "revolving_utilization_pct": 30.8, "total_installment_balance": 42000.00,
                    "monthly_installment_payments": 1150.00, "late_payments_30d": 1,
                    "payment_history_pct": 98.0},
    },
    "business_credit": {
        "description": "Business credit report summary (D&B / Experian style), one row.",
        "required": ["business_name", "report_date", "paydex_score", "years_in_business",
                     "total_trade_experiences", "current_pct", "days_beyond_terms_avg", "high_credit",
                     "total_balance_outstanding"],
        "optional": ["duns_number", "intelliscore", "sic_code", "industry", "payment_trend", "derogatory_count",
                     "liens", "judgments", "ucc_filings", "bankruptcy_flag", "d_and_b_rating",
                     "annual_revenue", "employees", "trade_payment_index"],
        "allowed_values": {"payment_trend": ["improving", "stable", "declining"]},
        "notes": "current_pct is the % of trade experiences paid on time. Omitted counts (liens, judgments, ucc_filings) are treated as 0.",
        "example": {"business_name": "Apex Manufacturing Corp", "report_date": "2026-01-20", "paydex_score": 78,
                    "years_in_business": 12, "total_trade_experiences": 24, "current_pct": 82.0,
                    "days_beyond_terms_avg": 8.5, "high_credit": 500000.00,
                    "total_balance_outstanding": 385000.00, "payment_trend": "stable", "liens": 0},
    },
}

ClientData = Annotated[
    Optional[dict[str, Union[str, list[dict]]]],
    Field(description=(
        "The business's own data, to analyze it instead of the bundled demo company. "
        "Keys are data file names (accounts, transactions, vendors, fx_rates, covenants, "
        "personal_credit, business_credit). Each value is either CSV text with a header row, "
        "or a list of row objects. Call get_data_format for the columns. Data is used for this "
        "call only and not stored."
    )),
]
DataDir = Annotated[
    Optional[str],
    Field(description="Path to a local folder of CSVs named like accounts.csv, vendors.csv, etc. Ignored if `data` is given."),
]


def _to_frame(name: str, value) -> pd.DataFrame:
    if isinstance(value, str):
        return pd.read_csv(io.StringIO(value.strip()))
    if isinstance(value, list):
        return pd.DataFrame(value)
    raise ValueError(f"'{name}' must be CSV text or a list of row objects.")


@contextmanager
def _source(data, data_dir, needs: list[str], needs_any: Optional[list[str]] = None):
    """Yield (folder, label) for the tools to read from: provided data > folder > default."""
    if data:
        clean = {}
        for key, value in data.items():
            name = key.lower().removesuffix(".csv").strip()
            if name not in DATA_FILES:
                raise ValueError(f"Unknown data file '{key}'. Valid names: {', '.join(DATA_FILES)}.")
            df = _to_frame(name, value)
            df.columns = [str(c).strip() for c in df.columns]
            missing = [c for c in DATA_FILES[name]["required"] if c not in df.columns]
            if missing:
                raise ValueError(f"'{name}' is missing required columns: {', '.join(missing)}. "
                                 f"Call get_data_format for the full format.")
            if df.empty:
                raise ValueError(f"'{name}' has no rows.")
            clean[name] = df
        lacking = [n for n in needs if n not in clean]
        if lacking:
            raise ValueError(f"This tool needs: {', '.join(lacking)}. Provide them in `data` "
                             f"(see get_data_format).")
        if needs_any and not any(n in clean for n in needs_any):
            raise ValueError(f"This tool needs at least one of: {', '.join(needs_any)}.")
        with tempfile.TemporaryDirectory(prefix="treasuryos-") as tmp:
            for name, df in clean.items():
                df.to_csv(os.path.join(tmp, f"{name}.csv"), index=False)
            yield tmp, "provided"
    elif data_dir and HOSTED:
        raise ValueError("data_dir isn't available on the hosted server. Pass the business's data in `data` "
                         "or its figures as arguments instead.")
    elif data_dir:
        folder = os.path.expanduser(data_dir)
        if not os.path.isdir(folder):
            raise ValueError(f"Folder not found: {folder}")
        yield folder, "folder"
    else:
        yield DATA_DIR, "demo (Apex Manufacturing sample data)" if DEMO_MODE else "configured folder"


def _tag(result: dict, label: str) -> dict:
    out = {"data_source": label}
    out.update(result)
    return out


INSTRUCTIONS = """TreasuryOS: small-business loan readiness and cash-flow analysis using common bank lending criteria.
Use it for: loan readiness (SBA, term loans, lines of credit), cash flow and runway, credit reports,
loan covenant compliance, idle cash, paying bills early, and foreign-currency risk.
For "am I ready for a loan?" or "how do I get a business loan?" call score_loan_readiness first.
It works from a few numbers the owner can tell you (credit score, card usage, years in business,
cash on hand); ask for those rather than requiring documents. It returns a 0-100 score, what is
helping and hurting, the top fixes, loan types that fit, and what to bring to the bank.
If its `completeness` field says inputs are missing, say so: a low score may mean missing
information rather than a weak business. Ask for the missing items before drawing conclusions.
Results are advisory estimates, not lending decisions; each lender sets its own standards.

Data: with no data passed, tools analyze a bundled DEMO company (Apex Manufacturing).
To analyze a real business (for example, from statements, a balance sheet or a credit report
the user shares), call get_data_format, convert what you have into those columns, and pass it
in the `data` argument. Every result has a `data_source` field; always tell the user when
results come from demo data. Never invent numbers to fill required columns: ask the user.

Typical chains:
- Cash check: get_cash_position -> scan_idle_balances -> forecast_cash_position
- Company health: analyze_working_capital -> monitor_debt_covenants -> scan_fx_exposure
- Credit review: parse_credit_report -> assess_credit_position
Guardrails: flag DSCR < 1.25x, current ratio < 1.20x, leverage > 3.50x, covenant headroom < 10%.
Never recommend deploying cash below a 20% operating reserve. Format money as $1,250,000.00 and
show basis points as percentages (450 bps = 4.50%). Credit data is point-in-time; note the pull date."""

mcp = FastMCP("TreasuryOS", instructions=INSTRUCTIONS)


# Every tool only reads what it is given and calculates; nothing is written, sent or stored.
def _ro(title: str) -> dict:
    return {"title": title, "annotations": ToolAnnotations(title=title, readOnlyHint=True, destructiveHint=False,
                                                           idempotentHint=True, openWorldHint=False)}


@mcp.tool(**_ro("Data format guide"))
def get_data_format() -> dict:
    """Start here to analyze a real business instead of the demo. Shows how to pass its bank
    accounts, transactions, bills, loan covenants and credit reports to the other tools: required columns,
    allowed values and an example row for each."""
    used_by = {
        "accounts": ["score_loan_readiness", "get_cash_position", "scan_idle_balances", "forecast_cash_position", "assess_credit_position (optional)"],
        "transactions": ["score_loan_readiness (for the 90-day forecast)", "forecast_cash_position"],
        "vendors": ["optimize_payment_timing", "scan_fx_exposure"],
        "fx_rates": ["scan_fx_exposure (needed when any vendor is non-USD)"],
        "covenants": ["score_loan_readiness", "monitor_debt_covenants", "assess_credit_position (optional)"],
        "personal_credit": ["score_loan_readiness", "parse_credit_report", "assess_credit_position"],
        "business_credit": ["score_loan_readiness", "parse_credit_report", "assess_credit_position"],
    }
    return {
        "how_to_pass": ("Pass data={'accounts': <CSV text or list of row objects>, ...} to any tool. "
                        "Only include the files that tool needs. analyze_working_capital takes plain numbers instead."),
        "files": {name: {**spec, "used_by": used_by[name]} for name, spec in DATA_FILES.items()},
    }


@mcp.tool(**_ro("Loan readiness score"))
def score_loan_readiness(
    fico_score: Annotated[Optional[int], Field(description="Owner's personal credit score, if known (e.g. 700)")] = None,
    credit_card_utilization_pct: Annotated[Optional[float], Field(description="Share of credit card limits in use, % (e.g. 35)")] = None,
    late_payments_last_2_years: Annotated[Optional[int], Field(description="Number of late payments on the owner's credit in the last 2 years")] = None,
    recent_credit_inquiries: Annotated[Optional[int], Field(description="Credit applications in the last 6 months")] = None,
    years_in_business: Annotated[Optional[float], Field(description="How long the business has operated, in years")] = None,
    paydex_score: Annotated[Optional[int], Field(description="Business Paydex score (D&B), if known")] = None,
    days_late_paying_vendors: Annotated[Optional[float], Field(description="Average days past due on supplier bills, if known")] = None,
    tax_liens_or_judgments: Annotated[Optional[int], Field(description="Number of tax liens or legal judgments against the business")] = None,
    cash_on_hand: Annotated[Optional[float], Field(description="Total business cash across bank accounts, USD")] = None,
    number_of_bank_accounts: Annotated[Optional[int], Field(description="How many business bank accounts")] = None,
    existing_loan_status: Annotated[Optional[str], Field(description="Existing business loans: 'none', 'current' (all terms met), 'near_limit' (close to a covenant limit) or 'in_breach'")] = None,
    current_assets: float = 0.0, current_liabilities: float = 0.0,
    annual_revenue: float = 0.0, accounts_receivable: float = 0.0,
    accounts_payable: float = 0.0, annual_cogs: float = 0.0,
    data: ClientData = None, data_dir: DataDir = None) -> dict:
    """Am I ready for a business loan? Scores loan readiness 0-100 the way a bank would, across six
    areas: owner credit, business credit, cash, working capital, existing debt and documentation.
    Returns the score and rating, what's helping and hurting in each area, the top fixes in priority
    order, loan types that fit (line of credit, SBA 7(a), SBA microloan, equipment, invoice, term loan)
    with typical rates, and the documents to bring to the bank.
    Use for: "am I ready for a loan", "will the bank approve me", "can I get an SBA loan", "what should
    I fix before applying", "how do I get a business loan".
    Works from what the owner tells you in conversation: pass fico_score, credit_card_utilization_pct,
    years_in_business, cash_on_hand, existing_loan_status and any other figures they mention. Ask for
    the first four if missing; they matter most. For a fuller score, also pass documents in `data`
    (accounts, transactions, covenants, personal_credit, business_credit; see get_data_format) and
    balance-sheet figures in USD (current_assets and current_liabilities are both needed for the
    working-capital check). Self-reported figures are flagged in the result."""
    quick = {k: v for k, v in dict(
        fico_score=fico_score, credit_card_utilization_pct=credit_card_utilization_pct,
        late_payments_last_2_years=late_payments_last_2_years, recent_credit_inquiries=recent_credit_inquiries,
        years_in_business=years_in_business, paydex_score=paydex_score,
        days_late_paying_vendors=days_late_paying_vendors, tax_liens_or_judgments=tax_liens_or_judgments,
        cash_on_hand=cash_on_hand, number_of_bank_accounts=number_of_bank_accounts,
        existing_loan_status=existing_loan_status).items() if v is not None}
    if existing_loan_status is not None and existing_loan_status not in ("none", "current", "near_limit", "in_breach"):
        raise ValueError("existing_loan_status must be one of: none, current, near_limit, in_breach.")
    wc = (current_assets, current_liabilities, annual_revenue, accounts_receivable, accounts_payable, annual_cogs)
    if (quick or current_assets > 0) and not data and not data_dir:
        # The owner's own figures only: never mix in the bundled demo company.
        with tempfile.TemporaryDirectory(prefix="treasuryos-") as empty:
            return _tag(_score_loan_readiness(empty, *wc, **quick), "provided (self-reported)")
    with _source(data, data_dir, []) as (d, label):
        return _tag(_score_loan_readiness(d, *wc, **quick), label)


@mcp.tool(**_ro("Cash position"))
def get_cash_position(data: ClientData = None, data_dir: DataDir = None) -> dict:
    """How much cash does this business have? Totals bank balances across all accounts, by
    currency and account type (checking, savings, money market, CDs).
    Use for: "what's our cash position", "how much do we have in the bank". Needs: accounts."""
    with _source(data, data_dir, ["accounts"]) as (d, label):
        return _tag(_get_cash_position(data_dir=d), label)


@mcp.tool(**_ro("Idle cash finder"))
def scan_idle_balances(operating_reserve_pct: float = 0.20,
                       target_yield_bps: int = 450,
                       data: ClientData = None, data_dir: DataDir = None) -> dict:
    """Is this business leaving money on the table? Finds cash in checking and savings above a
    safe operating reserve that could earn more interest, and estimates the interest being missed.
    Use for: "where should we put extra cash", "are we earning enough on our deposits".
    Args: operating_reserve_pct (default 0.20 = keep 20%), target_yield_bps (default 450 = 4.50%). Needs: accounts."""
    with _source(data, data_dir, ["accounts"]) as (d, label):
        return _tag(_scan_idle_balances(d, operating_reserve_pct, target_yield_bps), label)


@mcp.tool(**_ro("Cash flow forecast"))
def forecast_cash_position(horizon_days: int = 90,
                           data: ClientData = None, data_dir: DataDir = None) -> dict:
    """Will this business run short of cash? Projects the bank balance 7-365 days ahead
    (default 90) from past money in and money out, and flags low runway.
    Use for: "can we make payroll", "cash flow forecast", "how much runway do we have".
    Needs: accounts, transactions."""
    with _source(data, data_dir, ["accounts", "transactions"]) as (d, label):
        return _tag(_forecast_cash_position(d, min(max(horizon_days, 7), 365)), label)


@mcp.tool(**_ro("Working capital check"))
def analyze_working_capital(current_assets: float, current_liabilities: float,
                            annual_revenue: float, accounts_receivable: float,
                            accounts_payable: float, annual_cogs: float) -> dict:
    """Is this business's working capital healthy enough to borrow or grow? From
    balance-sheet and income figures, calculates the current ratio, days to collect from customers, days to
    pay suppliers and the cash conversion cycle.
    Use for: "why are we always short on cash", "is my working capital OK for a loan".
    Takes plain numbers in USD; no data files needed."""
    return _analyze_working_capital(current_assets, current_liabilities,
                                    annual_revenue, accounts_receivable,
                                    accounts_payable, annual_cogs)


@mcp.tool(**_ro("Early-payment discount finder"))
def optimize_payment_timing(available_cash: float = 0.0,
                            data: ClientData = None, data_dir: DataDir = None) -> dict:
    """Should this business pay any bills early? Finds supplier early-payment discounts
    (like 2/10 net 30) worth taking, ranked by annualized return, within an optional cash budget.
    Use for: "which invoices should we pay early", "is the vendor discount worth it".
    Args: available_cash (0 = show all opportunities). Needs: vendors."""
    with _source(data, data_dir, ["vendors"]) as (d, label):
        return _tag(_optimize_payment_timing(d, available_cash), label)


@mcp.tool(**_ro("Currency risk check"))
def scan_fx_exposure(data: ClientData = None, data_dir: DataDir = None) -> dict:
    """Is this business exposed to currency swings? Finds unpaid bills owed in foreign
    currencies (EUR, GBP, etc.), estimates the value at risk and suggests hedging.
    Use for: "we pay suppliers in euros", "how much currency risk do we have". Needs: vendors, fx_rates."""
    with _source(data, data_dir, ["vendors", "fx_rates"]) as (d, label):
        return _tag(_scan_fx_exposure(d), label)


@mcp.tool(**_ro("Loan covenant check"))
def monitor_debt_covenants(data: ClientData = None, data_dir: DataDir = None) -> dict:
    """Is this business at risk of breaking its loan terms? Checks loan covenants
    (debt service coverage, leverage, current ratio, etc.) against current values and flags breaches and
    near-misses (within 10%).
    Use for: "are we in compliance with our loan", "covenant check". Needs: covenants."""
    with _source(data, data_dir, ["covenants"]) as (d, label):
        return _tag(_monitor_debt_covenants(d), label)


@mcp.tool(**_ro("Credit report summary"))
def parse_credit_report(data: ClientData = None, data_dir: DataDir = None) -> dict:
    """What do the credit reports say? Summarizes owner (FICO) and business (Paydex) credit:
    scores, card utilization, late payments, collections, liens and bankruptcies.
    Use when a user shares a credit report or asks "how's my credit for a business loan".
    Needs: personal_credit and/or business_credit."""
    with _source(data, data_dir, [], ["personal_credit", "business_credit"]) as (d, label):
        return _tag(_parse_credit_report(data_dir=d), label)


@mcp.tool(**_ro("Credit and lending capacity assessment"))
def assess_credit_position(annual_gross_income: float = 0.0,
                           data: ClientData = None, data_dir: DataDir = None) -> dict:
    """Can this business get a loan, and how much? Combines owner and business credit
    with cash and existing loan terms into an overall credit rating, the risks a lender will see, an
    estimated borrowing capacity and related banking products to consider.
    Use for: "am I ready for a business loan", "SBA loan readiness", "will the bank approve me".
    Args: annual_gross_income (owners' combined yearly income, for debt-to-income; 0 to skip).
    Needs: personal_credit and/or business_credit; accounts and covenants improve the result."""
    with _source(data, data_dir, [], ["personal_credit", "business_credit"]) as (d, label):
        return _tag(_assess_credit_position(data_dir=d, annual_gross_income=annual_gross_income), label)


SITE_URL = "https://gpbk-stuy.github.io/treasury-mcp-os/"

try:  # health check and a friendly landing response for the hosted server
    from starlette.responses import PlainTextResponse, RedirectResponse

    @mcp.custom_route("/health", methods=["GET"])
    async def _health(request):
        return PlainTextResponse("ok")

    @mcp.custom_route("/", methods=["GET"])
    async def _home(request):
        return RedirectResponse(SITE_URL)
except Exception:  # older SDKs without custom routes
    pass


def main():
    transport = os.environ.get("MCP_TRANSPORT", "stdio")
    if transport != "stdio":
        mcp.settings.host = os.environ.get("HOST", "0.0.0.0")
        mcp.settings.port = int(os.environ.get("PORT", "8000"))
        # Stateless: each request stands alone, so the server scales across instances and keeps no session data.
        mcp.settings.stateless_http = True
    mcp.run(transport=transport)


if __name__ == "__main__":
    main()
