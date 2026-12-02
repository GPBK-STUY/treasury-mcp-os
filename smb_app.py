"""
Credit Analysis for Business Owners
Get financing-ready. Know your numbers. Walk into the bank with confidence.
Run:  streamlit run smb_app.py
"""

import streamlit as st
import pandas as pd
import os
import sys
import io
import re
import tempfile
from pathlib import Path
from datetime import datetime

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from tools.aggregator import get_cash_position
from tools.forecaster import forecast_cash_position
from tools.working_capital import analyze_working_capital
from tools.covenant_monitor import monitor_debt_covenants
from tools.credit_parser import parse_credit_report
from tools.credit_assessor import assess_credit_position
from tools.readiness import compute_readiness

# ─── Config ─────────────────────────────────────────────────
st.set_page_config(page_title="Credit Analysis", page_icon="C", layout="wide", initial_sidebar_state="expanded")

# ─── Design System ──────────────────────────────────────────
NAVY = "#0B1426"
DARK_NAVY = "#060E1A"
CARD_BG = "#111D32"
CARD_BORDER = "#1E3050"
ACCENT = "#3B82F6"
ACCENT_LIGHT = "#60A5FA"
TEXT_PRIMARY = "#F1F5F9"
TEXT_SECONDARY = "#94A3B8"
TEXT_MUTED = "#64748B"
GREEN = "#10B981"
YELLOW = "#F59E0B"
RED = "#EF4444"
SURFACE = "#0F1A2E"

st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
    .stApp {{ background: {NAVY}; font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; }}
    .main .block-container {{ padding: 1.5rem 2rem 2rem; max-width: 1200px; }}
    #MainMenu, footer {{ visibility: hidden; }}

    section[data-testid="stSidebar"] {{
        background: {DARK_NAVY}; border-right: 1px solid {CARD_BORDER};
    }}
    section[data-testid="stSidebar"] .stMarkdown p,
    section[data-testid="stSidebar"] .stMarkdown li {{ color: {TEXT_SECONDARY}; font-size: 0.875rem; }}
    section[data-testid="stSidebar"] h1 {{ color: {TEXT_PRIMARY}; font-size: 1.25rem; font-weight: 600; letter-spacing: -0.01em; }}
    section[data-testid="stSidebar"] h3 {{ color: {TEXT_MUTED}; font-size: 0.7rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.08em; }}
    section[data-testid="stSidebar"] hr {{ border-color: {CARD_BORDER}; margin: 0.75rem 0; }}

    h1 {{ color: {TEXT_PRIMARY} !important; font-weight: 700 !important; font-size: 1.75rem !important; letter-spacing: -0.02em !important; margin-bottom: 0.25rem !important; }}
    h2 {{ color: {TEXT_PRIMARY} !important; font-weight: 600 !important; font-size: 1.25rem !important; letter-spacing: -0.01em !important; }}
    h3 {{ color: {TEXT_SECONDARY} !important; font-weight: 500 !important; font-size: 1rem !important; }}
    p, li {{ color: {TEXT_SECONDARY}; }}
    .stCaption p {{ color: {TEXT_MUTED} !important; font-size: 0.8rem !important; }}

    div[data-testid="stMetric"] {{
        background: {CARD_BG}; border: 1px solid {CARD_BORDER}; border-radius: 10px; padding: 1.25rem;
    }}
    div[data-testid="stMetric"] label {{ color: {TEXT_MUTED} !important; font-size: 0.75rem !important; font-weight: 500; text-transform: uppercase; letter-spacing: 0.05em; }}
    div[data-testid="stMetric"] [data-testid="stMetricValue"] {{ color: {TEXT_PRIMARY} !important; font-size: 1.5rem !important; font-weight: 700; }}
    div[data-testid="stMetric"] [data-testid="stMetricDelta"] {{ font-size: 0.8rem !important; }}

    .stDataFrame {{ border-radius: 10px; overflow: hidden; }}
    .stDataFrame [data-testid="stDataFrameResizable"] {{ background: {CARD_BG}; border: 1px solid {CARD_BORDER}; border-radius: 10px; }}

    .streamlit-expanderHeader {{
        background: {CARD_BG} !important; border: 1px solid {CARD_BORDER} !important;
        border-radius: 8px !important; color: {TEXT_PRIMARY} !important; font-weight: 500 !important; font-size: 0.9rem !important;
    }}
    .streamlit-expanderContent {{
        background: {SURFACE} !important; border: 1px solid {CARD_BORDER} !important;
        border-top: none !important; border-radius: 0 0 8px 8px !important;
    }}

    .stButton > button {{
        background: {ACCENT} !important; color: white !important; border: none !important;
        border-radius: 8px !important; font-weight: 600 !important; padding: 0.5rem 1.5rem !important; transition: all 0.2s !important;
    }}
    .stButton > button:hover {{ background: {ACCENT_LIGHT} !important; }}
    .stSlider label, .stNumberInput label, .stRadio label, .stFileUploader label {{ color: {TEXT_SECONDARY} !important; font-size: 0.85rem !important; }}
    .stRadio [data-testid="stMarkdownContainer"] p {{ color: {TEXT_SECONDARY} !important; }}
    .stAlert {{ border-radius: 8px; }}
    .stPlotlyChart, [data-testid="stArrowVegaLiteChart"] {{ background: {CARD_BG}; border-radius: 10px; padding: 0.5rem; border: 1px solid {CARD_BORDER}; }}

    .section-divider {{ border: none; border-top: 1px solid {CARD_BORDER}; margin: 1.5rem 0; }}
    .card {{ background: {CARD_BG}; border: 1px solid {CARD_BORDER}; border-radius: 10px; padding: 1.25rem; margin-bottom: 1rem; }}
    .card-header {{ color: {TEXT_MUTED}; font-size: 0.7rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 0.75rem; }}
    .card-value {{ color: {TEXT_PRIMARY}; font-size: 1.75rem; font-weight: 700; line-height: 1.2; }}
    .card-subtitle {{ color: {TEXT_SECONDARY}; font-size: 0.8rem; margin-top: 0.25rem; }}
    .dot-green {{ color: {GREEN}; }}
    .dot-yellow {{ color: {YELLOW}; }}
    .dot-red {{ color: {RED}; }}
    .status-row {{ display: flex; align-items: center; gap: 0.5rem; padding: 0.625rem 0; border-bottom: 1px solid {CARD_BORDER}; }}
    .status-row:last-child {{ border-bottom: none; }}
    .status-dot {{ width: 8px; height: 8px; border-radius: 50%; display: inline-block; flex-shrink: 0; }}
    .status-dot.green {{ background: {GREEN}; box-shadow: 0 0 6px {GREEN}40; }}
    .status-dot.yellow {{ background: {YELLOW}; box-shadow: 0 0 6px {YELLOW}40; }}
    .status-dot.red {{ background: {RED}; box-shadow: 0 0 6px {RED}40; }}
    .status-label {{ color: {TEXT_PRIMARY}; font-size: 0.875rem; font-weight: 500; }}
    .status-detail {{ color: {TEXT_MUTED}; font-size: 0.8rem; margin-left: auto; }}
    .stat-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem; }}
    .stat-item {{ padding: 0.5rem 0; }}
    .stat-label {{ color: {TEXT_MUTED}; font-size: 0.75rem; }}
    .stat-value {{ color: {TEXT_PRIMARY}; font-size: 0.9rem; font-weight: 500; }}
    .tag {{ display: inline-block; padding: 0.2rem 0.6rem; border-radius: 4px; font-size: 0.75rem; font-weight: 600; }}
    .tag-green {{ background: {GREEN}20; color: {GREEN}; }}
    .tag-yellow {{ background: {YELLOW}20; color: {YELLOW}; }}
    .tag-red {{ background: {RED}20; color: {RED}; }}
    .top-bar {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 1.5rem; }}
    .top-bar-title {{ color: {TEXT_PRIMARY}; font-size: 1.75rem; font-weight: 700; letter-spacing: -0.02em; }}
    .top-bar-sub {{ color: {TEXT_MUTED}; font-size: 0.85rem; }}

    .step-num {{
        display: inline-flex; align-items: center; justify-content: center;
        width: 28px; height: 28px; border-radius: 50%; font-weight: 700; font-size: 0.8rem;
        flex-shrink: 0;
    }}
    .step-active {{ background: {ACCENT}; color: white; }}
    .step-done {{ background: {GREEN}; color: white; }}
    .step-pending {{ background: {CARD_BORDER}; color: {TEXT_MUTED}; }}
</style>
""", unsafe_allow_html=True)


# ─── Session State ──────────────────────────────────────────
if "data_dir" not in st.session_state:
    st.session_state.data_dir = str(_DIR / "sample_data")
    st.session_state.using_sample = True
if "uploaded_files" not in st.session_state:
    st.session_state.uploaded_files = {}


# ─── Helpers ────────────────────────────────────────────────
def fmt(value, decimals=0):
    if value is None: return "—"
    if abs(value) >= 1_000_000: return f"${value/1_000_000:,.{decimals}f}M"
    if abs(value) >= 1_000: return f"${value/1_000:,.{decimals}f}K"
    return f"${value:,.{decimals}f}"

def dot_color(status):
    s = status.lower()
    if s in ("compliant","strong","healthy","excellent","good","positive","low_risk"): return "green"
    if s in ("warning","fair","moderate","marginal","medium_risk","needs_work"): return "yellow"
    return "red"

def status_html(status, label=None, detail=None):
    c = dot_color(status)
    lbl = label or status.replace("_"," ").title()
    d = f'<span class="status-detail">{detail}</span>' if detail else ""
    return f'<div class="status-row"><span class="status-dot {c}"></span><span class="status-label">{lbl}</span>{d}</div>'

def tag_html(status, text=None):
    c = dot_color(status)
    t = text or status.replace("_"," ").title()
    return f'<span class="tag tag-{c}">{t}</span>'

def metric_card(label, value, subtitle=""):
    sub = f'<div class="card-subtitle">{subtitle}</div>' if subtitle else ""
    return f'<div class="card"><div class="card-header">{label}</div><div class="card-value">{value}</div>{sub}</div>'

def run_safe(fn, *a, **kw):
    try: return fn(*a, **kw), None
    except FileNotFoundError as e: return None, f"Missing: {e}"
    except Exception as e: return None, str(e)

def save_uploads(files):
    d = tempfile.mkdtemp(prefix="treasuryos_")
    for name, f in files.items():
        if hasattr(f, 'getbuffer'):
            with open(os.path.join(d, name), "wb") as out:
                out.write(f.getbuffer())
        elif isinstance(f, bytes):
            with open(os.path.join(d, name), "wb") as out:
                out.write(f)
    return d


# ─── File Type Auto-Detection ──────────────────────────────
_FILE_MAP_KEYWORDS = {
    "accounts.csv":          ["account", "balance", "bank", "checking", "savings", "deposit"],
    "transactions.csv":      ["transaction", "debit", "credit", "payment", "transfer", "date", "amount"],
    "vendors.csv":           ["vendor", "supplier", "payable", "invoice", "due_date", "discount"],
    "covenants.csv":         ["covenant", "ratio", "threshold", "compliance", "facility", "debt"],
    "fx_rates.csv":          ["currency", "exchange", "rate", "fx", "eur", "gbp", "jpy", "usd"],
    "personal_credit.csv":   ["fico", "credit_score", "utilization", "derogatory", "late_payment", "personal"],
    "business_credit.csv":   ["paydex", "dbt", "lien", "judgment", "years_in_business", "business"],
}

def _guess_csv_type(df, original_name=""):
    cols_lower = {c.lower().replace(" ", "_") for c in df.columns}
    name_lower = original_name.lower()
    best_match, best_score = None, 0
    for target_csv, keywords in _FILE_MAP_KEYWORDS.items():
        score = sum(2 for kw in keywords if any(kw in col for col in cols_lower))
        target_base = target_csv.replace(".csv", "")
        if target_base in name_lower:
            score += 5
        if score > best_score:
            best_score = score
            best_match = target_csv
    return best_match if best_score >= 2 else None

def _parse_excel(file_bytes, filename):
    results = {}
    try:
        import openpyxl
        xls = pd.ExcelFile(io.BytesIO(file_bytes), engine="openpyxl")
        for sheet in xls.sheet_names:
            df = pd.read_excel(xls, sheet_name=sheet)
            if df.empty: continue
            csv_type = _guess_csv_type(df, f"{filename}_{sheet}")
            if csv_type and csv_type not in results:
                buf = io.BytesIO(); df.to_csv(buf, index=False)
                results[csv_type] = buf.getvalue()
        if not results and len(xls.sheet_names) == 1:
            df = pd.read_excel(xls, sheet_name=0)
            csv_type = _guess_csv_type(df, filename)
            if csv_type:
                buf = io.BytesIO(); df.to_csv(buf, index=False)
                results[csv_type] = buf.getvalue()
    except Exception: pass
    return results

def _extract_pdf_text(file_bytes):
    """Extract all text from a PDF."""
    text = ""
    try:
        import pdfplumber
        pdf = pdfplumber.open(io.BytesIO(file_bytes))
        for pg in pdf.pages:
            pg_text = pg.extract_text()
            if pg_text:
                text += pg_text + "\n"
        pdf.close()
    except Exception:
        pass
    return text


def _parse_text_to_credit(text, filename):
    """Try to extract credit data from raw text using pattern matching.
    Handles Experian, TransUnion, Equifax, Credit Karma, and generic credit reports."""
    import re
    results = {}
    text_lower = text.lower()

    # ── Personal Credit Report Detection ──
    # Broad detection — catch any credit bureau report format
    personal_indicators = [
        "fico", "credit score", "vantagescore", "transunion", "equifax", "experian",
        "payment history", "revolving", "utilization", "inquiries", "inquires",
        "tradeline", "credit report", "derogatory", "collections", "collection",
        "credit karma", "annual credit report", "credit limit", "account history",
        "potentially negative", "credit usage", "credit limit used",
        "account summary", "account details", "account information",
        "hard inquir", "soft inquir", "public record", "open accounts",
        "closed accounts", "past due", "amount owed", "credit card",
        "payment status", "negative items", "regular accounts",
        "total balance", "total accounts", "on-time", "on time",
    ]
    personal_hits = sum(1 for k in personal_indicators if k in text_lower)

    if personal_hits >= 2:
        row = {
            "borrower_name": "", "ssn_last4": "", "credit_score": 0, "score_model": "FICO 8",
            "report_date": "", "total_tradelines": 0, "open_tradelines": 0,
            "derogatory_marks": 0, "collections": 0, "public_records": 0,
            "total_revolving_balance": 0, "total_revolving_limit": 0,
            "revolving_utilization_pct": 0, "total_installment_balance": 0,
            "monthly_installment_payments": 0, "oldest_account_years": 0,
            "recent_inquiries_6mo": 0, "late_payments_30d": 0, "late_payments_60d": 0,
            "late_payments_90d": 0, "payment_history_pct": 0, "bankruptcies": 0,
            "foreclosures": 0, "tax_liens": 0,
        }

        # ── Credit Score (many formats) ──
        score_patterns = [
            # "FICO Score 8: 742" or "FICO® Score 742"
            r'fico[®\s]*(?:score)?[\s:]*(?:8|2|9|10)?[\s:]*(\d{3})',
            # "VantageScore 3.0: 718" or "VantageScore® 3.0 718"
            r'vantage\s*score[®\s]*[\d.]*[\s:]*(\d{3})',
            # "Credit Score: 742" or "Credit Score 742"
            r'credit\s*score[\s:\-]*(\d{3})',
            # "Your score: 742" or "Your Score 742"
            r'your\s*score[\s:\-]*(\d{3})',
            # "Score: 742"
            r'score[\s:\-]+(\d{3})',
            # "TransUnion Credit Score: 718"
            r'(?:transunion|equifax|experian)\s*(?:credit\s*)?score[\s:\-]*(\d{3})',
            # Standalone 3-digit number near score context (last resort)
            r'(?:score|fico|vantage)[\s\S]{0,20}?(\d{3})',
            # "742" right after "FICO" within 30 chars
            r'fico[\s\S]{0,30}?(\d{3})',
        ]
        for pat in score_patterns:
            for m in re.finditer(pat, text_lower):
                val = int(m.group(1))
                if 300 <= val <= 850:
                    row["credit_score"] = val
                    break
            if row["credit_score"] > 0:
                break

        # ── Utilization / Credit Usage ──
        util_patterns = [
            r'(?:credit\s*usage|utilization|credit\s*limit\s*used)[\s:\-]*([\d.]+)\s*%',
            r'([\d.]+)\s*%\s*(?:utilization|credit\s*usage|of\s*credit\s*(?:limit\s*)?used)',
            r'(?:revolving\s*)?utilization[\s:\-]*([\d.]+)',
            r'usage[\s:\-]*([\d.]+)\s*%',
        ]
        for pat in util_patterns:
            m = re.search(pat, text_lower)
            if m:
                val = float(m.group(1))
                if 0 <= val <= 100:
                    row["revolving_utilization_pct"] = val
                    break

        # ── Payment History ──
        hist_patterns = [
            r'(?:payment\s*history|on[\-\s]time\s*payments?)[\s:\-]*([\d.]+)\s*%',
            r'([\d.]+)\s*%\s*(?:on[\-\s]time|payment\s*history)',
        ]
        for pat in hist_patterns:
            m = re.search(pat, text_lower)
            if m:
                val = float(m.group(1))
                if 0 <= val <= 100:
                    row["payment_history_pct"] = val
                    break

        # ── Account Counts ──
        acct_patterns = [
            # "Total Accounts: 18" or "Total Accounts 18"
            (r'total\s*accounts[\s:\-]*(\d+)', "total_tradelines"),
            (r'(\d+)\s*total\s*accounts', "total_tradelines"),
            # "Open Accounts: 12"
            (r'open\s*accounts[\s:\-]*(\d+)', "open_tradelines"),
            (r'(\d+)\s*open\s*accounts', "open_tradelines"),
            # "Closed Accounts: 6"
            # Tradelines format
            (r'total\s*tradelines[\s:\-]*(\d+)', "total_tradelines"),
            (r'(\d+)\s*(?:total\s*)?tradelines', "total_tradelines"),
            (r'open\s*tradelines[\s:\-]*(\d+)', "open_tradelines"),
        ]
        for pat, field in acct_patterns:
            if row[field] == 0:
                m = re.search(pat, text_lower)
                if m:
                    row[field] = int(m.group(1))

        # ── Late Payments ──
        late_patterns_30 = [
            r'30\s*(?:days?\s*)?(?:late|past\s*due)[\s:\-]*(\d+)',
            r'(\d+)\s*(?:times?\s*)?30\s*(?:days?\s*)?(?:late|past\s*due)',
            r'(?:late|past\s*due)\s*30[\s:\-]*(\d+)',
        ]
        late_patterns_60 = [
            r'60\s*(?:days?\s*)?(?:late|past\s*due)[\s:\-]*(\d+)',
            r'(\d+)\s*(?:times?\s*)?60\s*(?:days?\s*)?(?:late|past\s*due)',
        ]
        late_patterns_90 = [
            r'90\s*(?:days?\s*)?(?:late|past\s*due)[\s:\-]*(\d+)',
            r'(\d+)\s*(?:times?\s*)?90\s*(?:days?\s*)?(?:late|past\s*due)',
        ]
        for pat in late_patterns_30:
            m = re.search(pat, text_lower)
            if m: row["late_payments_30d"] = int(m.group(1)); break
        for pat in late_patterns_60:
            m = re.search(pat, text_lower)
            if m: row["late_payments_60d"] = int(m.group(1)); break
        for pat in late_patterns_90:
            m = re.search(pat, text_lower)
            if m: row["late_payments_90d"] = int(m.group(1)); break

        # ── Derogatory / Negative Items ──
        derog_patterns = [
            r'(\d+)\s*(?:derogatory|negative)\s*(?:items?|marks?|accounts?)',
            r'(?:derogatory|negative)\s*(?:items?|marks?|accounts?)[\s:\-]*(\d+)',
            r'potentially\s*negative\s*items[\s:\-]*(\d+)',
        ]
        for pat in derog_patterns:
            m = re.search(pat, text_lower)
            if m: row["derogatory_marks"] = int(m.group(1)); break

        # ── Collections ──
        coll_patterns = [
            r'(\d+)\s*(?:collection|collections)\s*(?:account|item)',
            r'(?:collection|collections)[\s:\-]*(\d+)',
            r'(\d+)\s*(?:accounts?\s*)?in\s*collection',
        ]
        for pat in coll_patterns:
            m = re.search(pat, text_lower)
            if m: row["collections"] = int(m.group(1)); break

        # ── Inquiries ──
        inq_patterns = [
            r'hard\s*inquir(?:y|ies)[\s:\-]*(\d+)',
            r'(\d+)\s*hard\s*inquir',
            r'(?:credit\s*)?inquir(?:y|ies)[\s:\-]*(\d+)',
            r'(\d+)\s*(?:recent\s*)?inquir',
        ]
        for pat in inq_patterns:
            m = re.search(pat, text_lower)
            if m: row["recent_inquiries_6mo"] = int(m.group(1)); break

        # ── Public Records / Bankruptcies ──
        bk_patterns = [
            r'(\d+)\s*bankruptc',
            r'bankruptc(?:y|ies)[\s:\-]*(\d+)',
        ]
        for pat in bk_patterns:
            m = re.search(pat, text_lower)
            if m: row["bankruptcies"] = int(m.group(1)); break

        lien_patterns = [r'(\d+)\s*(?:tax\s*)?lien', r'(?:tax\s*)?lien[\s:\-]*(\d+)']
        for pat in lien_patterns:
            m = re.search(pat, text_lower)
            if m: row["tax_liens"] = int(m.group(1)); break

        # ── Balances ──
        bal_patterns = [
            (r'(?:revolving|credit\s*card)\s*balance[\s:\-]*\$?([\d,]+)', "total_revolving_balance"),
            (r'(?:revolving|credit\s*card)\s*(?:credit\s*)?limit[\s:\-]*\$?([\d,]+)', "total_revolving_limit"),
            (r'(?:total\s*)?(?:revolving|credit\s*card)\s*balance[\s:\-]*\$?([\d,]+)', "total_revolving_balance"),
            (r'installment\s*balance[\s:\-]*\$?([\d,]+)', "total_installment_balance"),
            (r'total\s*balance[\s:\-]*\$?([\d,]+)', "total_revolving_balance"),
            (r'total\s*(?:credit\s*)?limit[\s:\-]*\$?([\d,]+)', "total_revolving_limit"),
            (r'amount\s*owed[\s:\-]*\$?([\d,]+)', "total_revolving_balance"),
        ]
        for pat, field in bal_patterns:
            if row[field] == 0:
                m = re.search(pat, text_lower)
                if m:
                    row[field] = float(m.group(1).replace(",", ""))

        # Accept if we found a score OR enough other data points
        data_points = sum(1 for v in row.values() if v and v != 0 and v != "" and v != "FICO 8")
        if row["credit_score"] > 0 or data_points >= 4:
            # If no score but we have data, set a flag score so it still processes
            if row["credit_score"] == 0:
                row["credit_score"] = 1  # Will show as "no score found" in the engine
            df = pd.DataFrame([row])
            buf = io.BytesIO(); df.to_csv(buf, index=False)
            results["personal_credit.csv"] = buf.getvalue()

    # ── Business Credit Report Detection ──
    business_indicators = ["paydex", "duns", "d&b", "dun & bradstreet", "experian business",
                           "intelliscore", "business credit", "trade experiences",
                           "days beyond terms", "payment trend", "ucc filing",
                           "sic code", "naics", "nav.com"]
    business_hits = sum(1 for k in business_indicators if k in text_lower)

    if business_hits >= 2:
        row = {
            "business_name": "", "duns_number": "", "report_date": "",
            "paydex_score": 0, "intelliscore": 0, "years_in_business": 0,
            "sic_code": "", "industry": "", "total_trade_experiences": 0,
            "current_pct": 0, "days_beyond_terms_avg": 0, "high_credit": 0,
            "total_balance_outstanding": 0, "payment_trend": "stable",
            "derogatory_count": 0, "liens": 0, "judgments": 0, "ucc_filings": 0,
            "bankruptcy_flag": "false", "d_and_b_rating": "", "annual_revenue": 0,
            "employees": 0, "trade_payment_index": 0,
        }

        import re
        paydex = re.search(r'paydex[:\s]*(\d{1,3})', text_lower)
        if paydex:
            val = int(paydex.group(1))
            if 0 <= val <= 100: row["paydex_score"] = val

        yrs = re.search(r'(\d+)\s*(?:years?\s*in\s*business|years?\s*established|yrs)', text_lower)
        if yrs: row["years_in_business"] = int(yrs.group(1))

        dbt = re.search(r'(?:days?\s*beyond\s*terms?|dbt)[:\s]*([\d.]+)', text_lower)
        if dbt: row["days_beyond_terms_avg"] = float(dbt.group(1))

        trade_exp = re.search(r'(\d+)\s*trade\s*experience', text_lower)
        if trade_exp: row["total_trade_experiences"] = int(trade_exp.group(1))

        liens_m = re.search(r'(\d+)\s*lien', text_lower)
        if liens_m: row["liens"] = int(liens_m.group(1))

        judgments_m = re.search(r'(\d+)\s*judgment', text_lower)
        if judgments_m: row["judgments"] = int(judgments_m.group(1))

        ucc_m = re.search(r'(\d+)\s*ucc', text_lower)
        if ucc_m: row["ucc_filings"] = int(ucc_m.group(1))

        if row["paydex_score"] > 0 or row["years_in_business"] > 0:
            df = pd.DataFrame([row])
            buf = io.BytesIO(); df.to_csv(buf, index=False)
            results["business_credit.csv"] = buf.getvalue()

    # ── Bank Statement Detection ──
    bank_indicators = ["checking", "savings", "account number", "routing",
                       "beginning balance", "ending balance", "deposits",
                       "withdrawals", "statement period", "bank statement",
                       "available balance", "current balance", "account summary"]
    bank_hits = sum(1 for k in bank_indicators if k in text_lower)

    if bank_hits >= 2:
        import re
        accounts = []
        # Try to find balances
        balance_patterns = [
            r'(?:ending|current|available|closing)\s*balance[:\s]*\$?([\d,]+\.?\d*)',
            r'\$\s*([\d,]+\.?\d{2})\s*(?:ending|current|available|closing)',
        ]
        for pat in balance_patterns:
            for m in re.finditer(pat, text_lower):
                bal = float(m.group(1).replace(",", ""))
                if bal > 0:
                    accounts.append({
                        "account_id": f"ACCT-PDF-{len(accounts)+1}",
                        "bank_name": "From Statement",
                        "account_type": "checking",
                        "currency": "USD",
                        "balance": bal,
                        "yield_rate_bps": 0,
                        "last_updated": "",
                    })

        # If no specific balances found, try to find any large dollar amounts
        if not accounts:
            dollar_amounts = re.findall(r'\$\s*([\d,]+\.?\d{2})', text)
            amounts = [float(a.replace(",", "")) for a in dollar_amounts if float(a.replace(",", "")) > 1000]
            if amounts:
                # Use the largest as the balance (likely ending balance)
                bal = max(amounts)
                accounts.append({
                    "account_id": "ACCT-PDF-1",
                    "bank_name": "From Statement",
                    "account_type": "checking",
                    "currency": "USD",
                    "balance": bal,
                    "yield_rate_bps": 0,
                    "last_updated": "",
                })

        if accounts:
            df = pd.DataFrame(accounts)
            buf = io.BytesIO(); df.to_csv(buf, index=False)
            results["accounts.csv"] = buf.getvalue()

    return results


# ─── PDF Format Detection ────────────────────────────────────

def _is_text_bank_statement(text):
    """Detect bank statements that use a text-based transaction format (Credits:/Debits: sections)."""
    has_balance = bool(re.search(r'balance\s+\d{2}/\d{2}/\d{2}', text, re.IGNORECASE))
    has_sections = bool(re.search(r'^(credits?:|credit transactions|debits?:|debit transactions|other debits)',
                                   text, re.IGNORECASE | re.MULTILINE))
    return has_balance and has_sections


def _is_experian_business_credit(text):
    """Detect Experian Business Credit Advantage report."""
    text_lower = text.lower()
    hits = sum(1 for k in [
        "business credit score", "financial stability risk", "intelliscore",
        "days beyond payment terms", "trade experiences", "sbfe",
        "business credit advantage", "experian business",
    ] if k in text_lower)
    return hits >= 2


def _is_garbled_pdf(text, page_count=1):
    """Detect PDFs whose text is unreadable — either CID-encoded or custom font-remapped."""
    if not text or len(text.strip()) < 150:
        return True
    if text.count("(cid:") > 20:
        return True
    # Detect custom font encoding (Experian-style): chars map to wrong Unicode,
    # producing high symbol density and very few real English words.
    sample = text[:3000]
    symbols = sum(1 for c in sample if c in '!"#$%&\'()*+,-./:;<=>?@[\\]^_`{|}~')
    alphanum = sum(1 for c in sample if c.isalnum())
    total = symbols + alphanum
    if total > 0 and symbols / total > 0.35:
        return True
    return False


# ─── Bank Statement Text Parser ──────────────────────────────

def _categorize_bank_txn(desc, is_credit):
    d = desc.lower()
    if is_credit:
        return "ar_collection"
    if any(k in d for k in ["payroll", "adp", "paychex", "gusto"]):
        return "payroll"
    if any(k in d for k in ["insurance", "aflac", "bcbs"]):
        return "insurance"
    if any(k in d for k in ["rent", "lease", "mortgage"]):
        return "rent"
    if any(k in d for k in ["amex", "american express", "capital one", "chase card",
                              "citi card", "discover", "card online", "card payment",
                              "online pmt", "online payment"]):
        return "credit_card_payment"
    if any(k in d for k in ["irs", "tax dept", "dept rev"]):
        return "tax"
    if any(k in d for k in ["loan", "sba", "interest pmt"]):
        return "loan_payment"
    if "check" in d:
        return "check"
    return "ap_payment"


def _parse_txn_line(line):
    """Extract (MM/DD, description, amount_str) from a bank statement transaction line."""
    m = re.match(r'^(\d{2}/\d{2})\s+(.+)', line.strip())
    if not m:
        return None
    rest = m.group(2).strip()
    tokens = rest.split()
    if not tokens:
        return None
    last = tokens[-1]
    if not re.match(r'^[\d,]+\.\d{2}$', last):
        return None
    return m.group(1), ' '.join(tokens[:-1]), last


def _parse_text_bank_statement(text):
    """Parse bank statements where transactions are in plain text (Credits:/Debits: sections)."""
    results = {}

    # Account number from XXXXXXXX#### pattern
    acct_match = re.search(r'X{4,}(\d{4})', text)
    acct_suffix = acct_match.group(1) if acct_match else "UNKNOWN"
    account_id = f"ACCT-{acct_suffix}"

    # Bank name from known identifiers
    text_lower = text.lower()
    if "pinnacle" in text_lower or "pnfp" in text_lower:
        bank_name = "Pinnacle Financial"
    elif "bank of america" in text_lower or "bofa" in text_lower:
        bank_name = "Bank of America"
    elif "wells fargo" in text_lower:
        bank_name = "Wells Fargo"
    elif "chase" in text_lower:
        bank_name = "JPMorgan Chase"
    elif "truist" in text_lower:
        bank_name = "Truist"
    elif "regions" in text_lower:
        bank_name = "Regions Bank"
    else:
        bank_name = "Bank"

    account_type = "savings" if "savings" in text_lower else "checking"

    # Extract ending balance and statement year
    # Look for "Balance MM/DD/YY" then find the dollar amount on same or next line
    lines = text.split('\n')
    balance_values = []
    statement_year = str(datetime.now().year)

    for i, line in enumerate(lines):
        bm = re.match(r'Balance\s+(\d{2})/(\d{2})/(\d{2})', line.strip(), re.IGNORECASE)
        if bm:
            statement_year = "20" + bm.group(3)
            # Check same line for dollar amount
            m = re.search(r'\$?([\d,]+\.\d{2})', line[bm.end():])
            if m:
                balance_values.append(float(m.group(1).replace(',', '')))
            elif i + 1 < len(lines):
                # Check next line
                m = re.search(r'\$?([\d,]+\.\d{2})', lines[i + 1])
                if m:
                    balance_values.append(float(m.group(1).replace(',', '')))

    ending_balance = balance_values[-1] if balance_values else 0.0
    last_date = ""
    date_matches = re.findall(r'Balance\s+(\d{2})/(\d{2})/(\d{2})', text, re.IGNORECASE)
    if date_matches:
        mm, dd, yy = date_matches[-1]
        last_date = f"20{yy}-{mm}-{dd}"

    accounts_df = pd.DataFrame([{
        "account_id": account_id, "bank_name": bank_name,
        "account_type": account_type, "currency": "USD",
        "balance": ending_balance, "yield_rate_bps": 0,
        "last_updated": last_date or str(datetime.now().date()),
    }])
    buf = io.BytesIO(); accounts_df.to_csv(buf, index=False)
    results["accounts.csv"] = buf.getvalue()

    # Parse transactions line by line
    year = statement_year
    in_credits = in_debits = False
    transactions = []

    CREDIT_HEADERS = {'credits:', 'credit transactions', 'credits'}
    DEBIT_HEADERS  = {'debits:', 'debit transactions', 'debits', 'other debits', 'checks:', 'checks'}
    STOP_RE = re.compile(r'^(total credits|total debits|balance \d{2}/\d{2}/\d{2})', re.IGNORECASE)

    for line in lines:
        ls = line.strip()
        if not ls:
            continue
        if STOP_RE.match(ls):
            in_credits = in_debits = False
            continue
        if ls.lower() in CREDIT_HEADERS:
            in_credits = True; in_debits = False; continue
        if ls.lower() in DEBIT_HEADERS:
            in_credits = False; in_debits = True; continue
        if not (in_credits or in_debits):
            continue

        parsed = _parse_txn_line(ls)
        if parsed:
            mm_dd, desc, amt_str = parsed
            mm, dd = mm_dd.split('/')
            amt = float(amt_str.replace(',', ''))
            if in_debits:
                amt = -amt
            transactions.append({
                "date": f"{year}-{mm}-{dd}",
                "account_id": account_id,
                "description": desc,
                "amount": amt,
                "category": _categorize_bank_txn(desc, in_credits),
            })

    if transactions:
        txn_df = pd.DataFrame(transactions)
        buf2 = io.BytesIO(); txn_df.to_csv(buf2, index=False)
        results["transactions.csv"] = buf2.getvalue()

    return results


# ─── Experian Business Credit Parser ────────────────────────

def _parse_experian_business_credit_text(text):
    """Extract business_credit.csv from Experian Business Credit Advantage PDF text."""
    text_lower = text.lower()
    row = {
        "business_name": "", "duns_number": "", "report_date": "",
        "paydex_score": 0, "intelliscore": 0, "years_in_business": 0,
        "sic_code": "", "industry": "", "total_trade_experiences": 0,
        "current_pct": 0, "days_beyond_terms_avg": 0, "high_credit": 0,
        "total_balance_outstanding": 0, "payment_trend": "stable",
        "derogatory_count": 0, "liens": 0, "judgments": 0, "ucc_filings": 0,
        "bankruptcy_flag": "false", "d_and_b_rating": "", "annual_revenue": 0,
        "employees": 0, "trade_payment_index": 0,
    }

    # Business name — first line containing LLC/Inc/Corp etc (search line by line, no cross-line match)
    for _line in text.split('\n')[:25]:
        _m = re.search(r'([A-Z][A-Za-z0-9,. &\']+(?:LLC|Inc\.?|Corp\.?|Ltd\.?|LP|LLP))', _line)
        if _m and len(_m.group(1)) > 4:
            row["business_name"] = _m.group(1).strip()
            break

    # Report date
    date_m = re.search(r'(?:report\s*date|as\s*of|dated?)\s*:?\s*(\d{1,2}/\d{1,2}/\d{2,4})', text_lower)
    if date_m:
        raw_date = date_m.group(1)
        fmt = "%m/%d/%Y" if len(raw_date) > 8 else "%m/%d/%y"
        try:
            row["report_date"] = datetime.strptime(raw_date, fmt).strftime("%Y-%m-%d")
        except ValueError:
            row["report_date"] = raw_date

    # Experian Business Credit Score → use as intelliscore (and paydex placeholder)
    for pat in [
        r'receiving a score of (\d{1,3})',
        r'business\s*credit\s*score\s*[:\s]*(\d{1,3})',
        r'intelliscore\s*[:\s]*(\d{1,3})',
        r'(\d{1,3})\s*\n\s*business\s*\n?\s*credit\s*score',
    ]:
        m = re.search(pat, text_lower)
        if m:
            val = int(m.group(1))
            if 1 <= val <= 100:
                row["intelliscore"] = val
                row["paydex_score"] = val  # use as proxy for scoring engine
                break

    # Years in business
    for pat in [
        r'years?\s*in\s*business\s*[:\s]*(\d+)',
        r'(\d+)\s*years?\s*in\s*business',
        r'established\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\s+(\d{4})',
    ]:
        m = re.search(pat, text_lower)
        if m:
            val = int(m.group(1))
            if val > 1900:  # matched a year, compute age
                val = datetime.now().year - val
            if 0 < val < 200:
                row["years_in_business"] = val
                break

    # SIC code
    sic_m = re.search(r'sic\s*(?:code)?\s*:?\s*(\d{4})', text_lower)
    if sic_m:
        row["sic_code"] = sic_m.group(1)

    # Days beyond terms
    if re.search(r'does not yet have an estimated days beyond|insufficient information', text_lower):
        row["days_beyond_terms_avg"] = 0
    else:
        dbt_m = re.search(r'(?:days?\s*beyond\s*(?:payment\s*)?terms?|dbt)\s*[:\s]*([\d.]+)', text_lower)
        if dbt_m:
            row["days_beyond_terms_avg"] = float(dbt_m.group(1))

    # Payment trend
    if re.search(r'improving|positive trend', text_lower):
        row["payment_trend"] = "improving"
    elif re.search(r'declining|deteriorating|negative trend', text_lower):
        row["payment_trend"] = "declining"

    # Trade experiences / tradelines
    trade_m = re.search(r'(?:tradelines?|trade\s*experiences?)\s*[:\s]*(\d+)', text_lower)
    if trade_m:
        row["total_trade_experiences"] = int(trade_m.group(1))

    # UCC filings — count "Filing Number" occurrences in text
    ucc_count = len(re.findall(r'filing\s*number', text_lower))
    if ucc_count > 0:
        row["ucc_filings"] = ucc_count
    else:
        ucc_m = re.search(r'(\d+)\s*ucc\s*(?:filing|lien)', text_lower)
        if ucc_m:
            row["ucc_filings"] = int(ucc_m.group(1))

    # Tax liens (not UCC)
    tax_lien_m = re.search(r'(\d+)\s*tax\s*lien', text_lower)
    if tax_lien_m:
        row["liens"] = int(tax_lien_m.group(1))

    # Judgments
    j_m = re.search(r'(\d+)\s*judgment', text_lower)
    if j_m:
        row["judgments"] = int(j_m.group(1))

    # Bankruptcy
    if re.search(r'bankruptcy\s*[:\s]*(?:yes|true|1)', text_lower):
        row["bankruptcy_flag"] = "true"

    # Total outstanding balance
    bal_m = re.search(r'total\s*(?:balance|outstanding)\s*[:\s$]*([\d,]+)', text_lower)
    if bal_m:
        row["total_balance_outstanding"] = float(bal_m.group(1).replace(',', ''))

    if row["intelliscore"] > 0 or row["years_in_business"] > 0:
        df = pd.DataFrame([row])
        buf = io.BytesIO(); df.to_csv(buf, index=False)
        return {"business_credit.csv": buf.getvalue()}
    return {}


# ─── PDF Dispatcher ──────────────────────────────────────────

def _extract_pdf_text_with_fallback(file_bytes):
    """Extract PDF text using pdfplumber, falling back to PyMuPDF for CID-encoded fonts."""
    import pdfplumber
    pdf = pdfplumber.open(io.BytesIO(file_bytes))
    page_count = len(pdf.pages)
    all_text = ""
    for pg in pdf.pages:
        t = pg.extract_text()
        if t:
            all_text += t + "\n"
    pdf.close()

    if _is_garbled_pdf(all_text, page_count):
        try:
            import fitz  # PyMuPDF — handles CID fonts pdfplumber can't decode
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            pymupdf_text = "\n".join(page.get_text() for page in doc)
            doc.close()
            if len(pymupdf_text.strip()) > len(all_text.strip()):
                all_text = pymupdf_text
        except Exception:
            pass

    return all_text, page_count


def _parse_pdf(file_bytes, filename):
    """Returns (results_dict, failed_reason_or_None)."""
    results = {}
    failed_reason = None

    try:
        all_text, page_count = _extract_pdf_text_with_fallback(file_bytes)

        if _is_garbled_pdf(all_text, page_count):
            failed_reason = (
                "This PDF uses a font encoding that can't be read automatically. "
                "For credit reports, try downloading from Credit Karma or "
                "annualcreditreport.com instead. Scanned paper documents won't work — "
                "it needs to be a digital PDF export."
            )

        elif _is_text_bank_statement(all_text):
            results = _parse_text_bank_statement(all_text)

        elif _is_experian_business_credit(all_text):
            results = _parse_experian_business_credit_text(all_text)

        else:
            results = _parse_text_to_credit(all_text, filename)

            if not results:
                import pdfplumber as _pl
                pdf2 = _pl.open(io.BytesIO(file_bytes))
                for i, pg in enumerate(pdf2.pages):
                    for j, table in enumerate(pg.extract_tables()):
                        if not table or len(table) < 2:
                            continue
                        df = pd.DataFrame(table[1:], columns=table[0])
                        csv_type = _guess_csv_type(df, f"{filename}_p{i}_t{j}")
                        if csv_type and csv_type not in results:
                            buf = io.BytesIO(); df.to_csv(buf, index=False)
                            results[csv_type] = buf.getvalue()
                pdf2.close()

    except Exception as e:
        failed_reason = f"Parse error: {e}"

    return results, failed_reason

def _parse_docx(file_bytes, filename):
    results = {}
    try:
        from docx import Document
        doc = Document(io.BytesIO(file_bytes))

        # First try: extract tables
        for j, table in enumerate(doc.tables):
            rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
            if len(rows) < 2: continue
            df = pd.DataFrame(rows[1:], columns=rows[0])
            csv_type = _guess_csv_type(df, f"{filename}_t{j}")
            if csv_type and csv_type not in results:
                buf = io.BytesIO(); df.to_csv(buf, index=False)
                results[csv_type] = buf.getvalue()

        # Second try: if no tables found, extract text and parse with patterns
        if not results:
            text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
            if text.strip():
                text_results = _parse_text_to_credit(text, filename)
                for k, v in text_results.items():
                    if k not in results:
                        results[k] = v
    except Exception: pass
    return results

def _merge_csv(all_csvs, key, new_bytes):
    """First-write-wins for most types; merge rows for accounts and transactions."""
    if key not in all_csvs:
        all_csvs[key] = new_bytes
    elif key in ("accounts.csv", "transactions.csv"):
        try:
            existing = pd.read_csv(io.BytesIO(all_csvs[key]))
            new = pd.read_csv(io.BytesIO(new_bytes))
            merged = pd.concat([existing, new], ignore_index=True)
            if key == "accounts.csv":
                merged = merged.drop_duplicates(subset=["account_id"], keep="last")
            buf = io.BytesIO(); merged.to_csv(buf, index=False)
            all_csvs[key] = buf.getvalue()
        except Exception:
            pass


def parse_uploaded_files(uploaded_files):
    """Returns (all_csvs dict, parse_failures list of (filename, reason))."""
    all_csvs = {}
    parse_failures = []

    for uf in uploaded_files:
        fname = uf.name.lower()
        raw = uf.read(); uf.seek(0)

        if fname.endswith(".csv"):
            try:
                df = pd.read_csv(io.BytesIO(raw))
                csv_type = _guess_csv_type(df, uf.name)
                if csv_type:
                    _merge_csv(all_csvs, csv_type, raw)
                else:
                    safe_name = re.sub(r'[^a-z0-9_.]', '_', fname)
                    all_csvs[safe_name] = raw
            except Exception:
                pass

        elif fname.endswith((".xlsx", ".xls")):
            for k, v in _parse_excel(raw, uf.name).items():
                _merge_csv(all_csvs, k, v)

        elif fname.endswith(".pdf"):
            file_results, failed_reason = _parse_pdf(raw, uf.name)
            if failed_reason:
                parse_failures.append((uf.name, failed_reason))
            for k, v in file_results.items():
                _merge_csv(all_csvs, k, v)

        elif fname.endswith(".docx"):
            for k, v in _parse_docx(raw, uf.name).items():
                _merge_csv(all_csvs, k, v)

    return all_csvs, parse_failures


# ─── Sidebar ────────────────────────────────────────────────
with st.sidebar:
    st.markdown("# C  Credit Analysis")
    st.caption("For Business Owners")
    st.markdown("---")

    _nav_options = ["Home", "Get Your Score", "My Cash", "My Credit", "Business Health"]
    _default_idx = _nav_options.index(st.session_state.get("nav_page", "Home")) if st.session_state.get("nav_page", "Home") in _nav_options else 0
    page = st.radio("nav", _nav_options, index=_default_idx, label_visibility="collapsed")
    st.session_state.nav_page = page

    st.markdown("---")

    # ── Data source ──
    st.markdown("### Your Data")
    src = st.radio("src", ["Try Demo", "Upload My Files"], label_visibility="collapsed")

    if src == "Upload My Files":
        st.session_state.using_sample = False

        st.markdown(f"""<p style="color:{TEXT_SECONDARY};font-size:0.8rem;margin-bottom:0.25rem;">
        Upload these for the best score (most important first):</p>""", unsafe_allow_html=True)

        upload_guide = [
            ("1. Personal credit report", "Pull free from annualcreditreport.com or Credit Karma"),
            ("2. Business credit report", "From Nav.com, D&B, or Experian Business"),
            ("3. Bank statements", "Download from your bank as CSV or PDF"),
            ("4. Existing loan docs", "Any current loan agreements or covenant schedules"),
        ]
        for doc, source in upload_guide:
            st.markdown(f'<div style="padding:0.3rem 0;border-bottom:1px solid {CARD_BORDER};">'
                        f'<span style="color:{TEXT_PRIMARY};font-size:0.8rem;font-weight:600;">{doc}</span>'
                        f'<br><span style="color:{TEXT_MUTED};font-size:0.7rem;">{source}</span></div>',
                        unsafe_allow_html=True)

        st.markdown(f'<p style="color:{TEXT_MUTED};font-size:0.7rem;margin-top:0.5rem;">+ Enter your working capital numbers on the score page for best results</p>', unsafe_allow_html=True)
        st.caption("We accept CSV, Excel, Word, and PDF files.")

        uploaded_files = st.file_uploader(
            "Upload files",
            type=["csv", "xlsx", "xls", "docx", "pdf"],
            accept_multiple_files=True,
            key="multi_upload",
            label_visibility="collapsed"
        )
        if uploaded_files:
            parsed, parse_failures = parse_uploaded_files(uploaded_files)
            if parsed:
                st.session_state.data_dir = save_uploads(parsed)
                st.session_state.uploaded_files = parsed
                st.success(f"{len(parsed)} data source(s) loaded")
                for fname in parsed:
                    st.caption(f"  {fname}")
            for fail_name, fail_reason in parse_failures:
                st.warning(f"**{fail_name}** — {fail_reason}")
            if not parsed and not parse_failures:
                st.warning(
                    "We couldn't pull numbers from those files. "
                    "Try a digital PDF or CSV export from your bank's website, "
                    "or Credit Karma / Experian.com for credit reports."
                )
    else:
        st.session_state.using_sample = True
        st.session_state.data_dir = str(_DIR / "sample_data")

    st.markdown("---")
    st.markdown(f'<p style="color:{TEXT_MUTED}; font-size:0.7rem; text-align:center;">Credit Analysis v1.0</p>', unsafe_allow_html=True)


# ─── Main ───────────────────────────────────────────────────
DATA = st.session_state.data_dir
NOW = datetime.now().strftime("%b %d, %Y")


# ═══════════════════════════════════════════════════════════
#  HOME — LANDING PAGE
# ═══════════════════════════════════════════════════════════
if page == "Home":

    # ── Hero ──
    st.markdown(f"""
    <div style="text-align:center;padding:2.5rem 1rem 1.5rem;">
        <div style="font-size:2.5rem;font-weight:800;color:{TEXT_PRIMARY};line-height:1.2;letter-spacing:-0.03em;">
            Are you ready for<br>a business loan?
        </div>
        <div style="font-size:1.1rem;color:{TEXT_SECONDARY};margin-top:1rem;max-width:550px;margin-left:auto;margin-right:auto;">
            Find out in 5 minutes. See exactly what a bank will look at,
            what's helping you, and what to fix before you apply.
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

    # ── What you'll learn ──
    st.markdown(f"""
    <div style="text-align:center;margin-bottom:1.5rem;">
        <span style="color:{TEXT_MUTED};font-size:0.75rem;font-weight:600;text-transform:uppercase;letter-spacing:0.08em;">What you'll get</span>
    </div>
    """, unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(f"""<div class="card" style="text-align:center;min-height:180px;">
            <div style="font-size:2rem;margin-bottom:0.5rem;">📊</div>
            <div style="color:{TEXT_PRIMARY};font-weight:600;font-size:0.95rem;margin-bottom:0.5rem;">Your Readiness Score</div>
            <div style="color:{TEXT_SECONDARY};font-size:0.85rem;">A clear number from 0-100 showing how likely you are to get approved.</div>
        </div>""", unsafe_allow_html=True)
    with c2:
        st.markdown(f"""<div class="card" style="text-align:center;min-height:180px;">
            <div style="font-size:2rem;margin-bottom:0.5rem;">🎯</div>
            <div style="color:{TEXT_PRIMARY};font-weight:600;font-size:0.95rem;margin-bottom:0.5rem;">What to Fix First</div>
            <div style="color:{TEXT_SECONDARY};font-size:0.85rem;">A prioritized list of exactly what to improve before you walk into the bank.</div>
        </div>""", unsafe_allow_html=True)
    with c3:
        st.markdown(f"""<div class="card" style="text-align:center;min-height:180px;">
            <div style="font-size:2rem;margin-bottom:0.5rem;">💰</div>
            <div style="color:{TEXT_PRIMARY};font-weight:600;font-size:0.95rem;margin-bottom:0.5rem;">Loans You Qualify For</div>
            <div style="color:{TEXT_SECONDARY};font-size:0.85rem;">See which loan products match your profile — SBA, line of credit, equipment financing, and more.</div>
        </div>""", unsafe_allow_html=True)

    st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

    # ── How it works ──
    st.markdown(f"""
    <div style="text-align:center;margin-bottom:1.5rem;">
        <span style="color:{TEXT_MUTED};font-size:0.75rem;font-weight:600;text-transform:uppercase;letter-spacing:0.08em;">How it works</span>
    </div>
    """, unsafe_allow_html=True)

    s1, s2, s3 = st.columns(3)
    with s1:
        st.markdown(f"""<div class="card">
            <div style="color:{ACCENT};font-weight:700;font-size:1.1rem;margin-bottom:0.5rem;">Step 1</div>
            <div style="color:{TEXT_PRIMARY};font-weight:600;margin-bottom:0.25rem;">Upload your documents</div>
            <div style="color:{TEXT_SECONDARY};font-size:0.85rem;">Bank statements, credit reports — whatever you have. We accept PDF, Excel, Word, and CSV files.</div>
        </div>""", unsafe_allow_html=True)
    with s2:
        st.markdown(f"""<div class="card">
            <div style="color:{ACCENT};font-weight:700;font-size:1.1rem;margin-bottom:0.5rem;">Step 2</div>
            <div style="color:{TEXT_PRIMARY};font-weight:600;margin-bottom:0.25rem;">We analyze everything</div>
            <div style="color:{TEXT_SECONDARY};font-size:0.85rem;">Our engine checks the same things a bank does — your credit, cash, business history, and existing debt.</div>
        </div>""", unsafe_allow_html=True)
    with s3:
        st.markdown(f"""<div class="card">
            <div style="color:{ACCENT};font-weight:700;font-size:1.1rem;margin-bottom:0.5rem;">Step 3</div>
            <div style="color:{TEXT_PRIMARY};font-weight:600;margin-bottom:0.25rem;">Get your game plan</div>
            <div style="color:{TEXT_SECONDARY};font-size:0.85rem;">See your score, what to fix, which loans you qualify for, and what documents to bring to the bank.</div>
        </div>""", unsafe_allow_html=True)

    st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

    # ── CTA ──
    st.markdown(f"""
    <div style="text-align:center;padding:1rem 0 2rem;">
        <div style="color:{TEXT_SECONDARY};font-size:0.95rem;margin-bottom:1rem;">
            Ready? Click <b style="color:{TEXT_PRIMARY};">Get Your Score</b> in the sidebar to start.<br>
            Or try the demo first to see how it works.
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Quick-start buttons
    col_l, col_c, col_r = st.columns([1, 2, 1])
    with col_c:
        if st.button("See a Demo Score", type="primary", use_container_width=True):
            st.session_state.using_sample = True
            st.session_state.data_dir = str(_DIR / "sample_data")
            st.session_state.nav_page = "Get Your Score"
            st.rerun()


# ═══════════════════════════════════════════════════════════
#  PAGE 2: GET YOUR SCORE (Financing Readiness)
# ═══════════════════════════════════════════════════════════
elif page == "Get Your Score":
    st.markdown(f'<div class="top-bar"><div><div class="top-bar-title">Get Your Financing Score</div><div class="top-bar-sub">See how a bank will evaluate your business &middot; {NOW}</div></div></div>', unsafe_allow_html=True)

    # ── Onboarding for demo users ──
    if st.session_state.get("using_sample", True):
        st.info(
            "**You're viewing a demo.** To see your real score, switch to "
            "**Upload My Files** in the sidebar and drop in your bank statements "
            "and credit reports. We accept CSV, Excel, Word, and PDF."
        )

    # ── Collect all data ──
    cash, cash_e = run_safe(get_cash_position, DATA)
    cov, cov_e = run_safe(monitor_debt_covenants, DATA)
    credit, credit_e = run_safe(parse_credit_report, DATA)
    assessment, assess_e = run_safe(assess_credit_position, DATA)

    # ── Optional working capital inputs ──
    with st.expander("Optional: Enter your working capital numbers for a more accurate score"):
        st.caption("You can find these on your balance sheet and P&L statement.")
        wc_c1, wc_c2 = st.columns(2)
        with wc_c1:
            fr_current_assets = st.number_input("Current Assets ($)", min_value=0, value=0, step=1, key="fr_ca")
            fr_accounts_receivable = st.number_input("Accounts Receivable ($)", min_value=0, value=0, step=1, key="fr_ar")
            fr_annual_revenue = st.number_input("Annual Revenue ($)", min_value=0, value=0, step=1, key="fr_rev")
        with wc_c2:
            fr_current_liabilities = st.number_input("Current Liabilities ($)", min_value=0, value=0, step=1, key="fr_cl")
            fr_accounts_payable = st.number_input("Accounts Payable ($)", min_value=0, value=0, step=1, key="fr_ap")
            fr_annual_cogs = st.number_input("Annual COGS ($)", min_value=0, value=0, step=1, key="fr_cogs")

    wc_data = None
    if fr_current_assets > 0 and fr_current_liabilities > 0:
        wc_data, _ = run_safe(analyze_working_capital,
                              float(fr_current_assets), float(fr_current_liabilities),
                              float(fr_annual_revenue), float(fr_accounts_receivable),
                              float(fr_accounts_payable), float(fr_annual_cogs))

    # ════════════════════════════════════════════════════════
    #  SCORING ENGINE — shared with the MCP server (tools/readiness.py)
    # ════════════════════════════════════════════════════════
    forecast = run_safe(forecast_cash_position, DATA, 90)[0] if cash else None
    readiness = compute_readiness(credit=credit, cash=cash, forecast=forecast,
                                  working_capital=wc_data, covenants=cov)
    _CAT_LABEL = {"Personal Credit": "Your Personal Credit", "Business Credit": "Your Business Credit",
                  "Cash Position": "Your Cash Position"}
    cat_scores = {c["category"]: c["score"] for c in readiness["categories"]}

    overall_score = readiness["score"]
    overall_status = readiness["rating"]
    score_color = GREEN if overall_score >= 75 else YELLOW if overall_score >= 50 else RED

    st.markdown(f"""<div class="card" style="text-align:center;padding:2rem;">
<div class="card-header">YOUR FINANCING READINESS SCORE</div>
<div style="font-size:4rem;font-weight:800;color:{score_color};line-height:1;">{overall_score:.0f}</div>
<div style="font-size:1rem;color:{TEXT_SECONDARY};margin-top:0.5rem;">out of 100</div>
<div style="margin-top:1rem;">{tag_html(overall_status)}</div>
</div>""", unsafe_allow_html=True)
    if readiness["missing_inputs"]:
        st.caption(f"Missing so far: {', '.join(readiness['missing_inputs'])}. "
                   "Missing items count as zero, so adding them will raise your score.")

    # ── Category Breakdown ──
    st.markdown('<hr class="section-divider">', unsafe_allow_html=True)
    st.markdown("### What's Helping and What's Hurting")

    for cat in readiness["categories"]:
        cat_name = _CAT_LABEL.get(cat["category"], cat["category"])
        cat_score = cat["score"]
        cat_weight = cat["weight_pct"] / 100
        cat_weighted = cat_score * cat_weight
        cat_status = cat["status"]

        with st.expander(f"{cat_name} — {cat_score}/100 ({cat_weight*100:.0f}% of your score)"):
            c1, c2, c3 = st.columns(3)
            c1.metric("Score", f"{cat_score}/100")
            c2.metric("Weight", f"{cat_weight*100:.0f}%")
            c3.metric("Points", f"{cat_weighted:.0f}")

            if cat["findings"]:
                st.markdown("**What we found:**")
                for f in cat["findings"]:
                    st.markdown(status_html(cat_status, f), unsafe_allow_html=True)

            if cat["actions"]:
                st.markdown("**What to do:**")
                for a in cat["actions"]:
                    st.markdown(f"- {a}")

    # ── Top Actions ──
    st.markdown('<hr class="section-divider">', unsafe_allow_html=True)
    st.markdown("### Your Top Action Items")
    st.caption("Fix these before walking into the bank.")

    if readiness["top_actions"]:
        for item in readiness["top_actions"]:
            s = cat_scores[item["category"]]
            urgency = "weak" if s < 30 else "fair" if s < 60 else "strong"
            st.markdown(status_html(urgency, f'{item["priority"]}. {item["action"]}',
                                    _CAT_LABEL.get(item["category"], item["category"])), unsafe_allow_html=True)
    else:
        st.markdown(status_html("strong", "You look ready — no major issues found"), unsafe_allow_html=True)

    # ── Loan Product Matcher ──
    st.markdown('<hr class="section-divider">', unsafe_allow_html=True)
    st.markdown("### Loans You May Qualify For")

    products = readiness["loan_options"]
    if products:
        for prod in products:
            with st.expander(f'{prod["product"]} — Est. Rate: {prod["typical_rate"]}'):
                st.markdown(f'Likelihood: {tag_html(prod["likelihood"])}', unsafe_allow_html=True)
                st.markdown(prod["detail"])
    else:
        st.warning("Upload your credit reports and bank statements so we can match you with loan products.")

    # ── Documentation Checklist ──
    st.markdown('<hr class="section-divider">', unsafe_allow_html=True)
    st.markdown("### What to Bring to the Bank")
    st.caption("Have these ready when you sit down with a banker.")

    for doc in readiness["bring_to_bank"]:
        st.markdown(status_html("strong", doc["document"], doc["why"]), unsafe_allow_html=True)
    st.caption(readiness["disclaimer"])


# ═══════════════════════════════════════════════════════════
#  PAGE 2: MY CASH
# ═══════════════════════════════════════════════════════════
elif page == "My Cash":
    st.markdown(f'<div class="top-bar"><div><div class="top-bar-title">My Cash</div><div class="top-bar-sub">Your money — where it is and where it\'s going &middot; {NOW}</div></div></div>', unsafe_allow_html=True)

    cash, cash_e = run_safe(get_cash_position, DATA)

    if cash_e:
        st.error(cash_e)
    elif cash:
        # ── Top line ──
        c1, c2 = st.columns(2)
        c1.metric("Total Cash on Hand", fmt(cash["total_balance"]))
        c2.metric("Number of Accounts", len(cash["accounts"]))

        # ── Accounts table ──
        st.markdown('<hr class="section-divider">', unsafe_allow_html=True)
        st.markdown("### Your Accounts")
        if cash.get("accounts"):
            df = pd.DataFrame(cash["accounts"])
            cols = [c for c in ["bank_name","account_type","currency","balance"] if c in df.columns]
            df = df[cols].copy()
            if "balance" in df.columns:
                df["balance"] = df["balance"].apply(lambda x: f"${x:,.2f}")
            df.columns = [c.replace("_"," ").title() for c in df.columns]
            st.dataframe(df, use_container_width=True, hide_index=True)

        # ── 90-day forecast ──
        st.markdown('<hr class="section-divider">', unsafe_allow_html=True)
        st.markdown("### 90-Day Cash Forecast")
        st.caption("Based on your recent transaction patterns")

        forecast, fc_e = run_safe(forecast_cash_position, DATA, 90)
        if fc_e:
            st.warning("Upload transaction history to see your forecast.")
        elif forecast and forecast.get("projections"):
            projs = forecast["projections"]
            df = pd.DataFrame(projs)
            if "ending_balance" in df.columns and "period" in df.columns:
                chart_df = df.set_index("period")[["ending_balance"]]
                chart_df.columns = ["Projected Balance"]
                st.line_chart(chart_df, color=ACCENT)

            if forecast.get("deficit_periods"):
                st.error(f'Heads up — you could run low on cash during: {", ".join(forecast["deficit_periods"])}')
            if forecast.get("recommendation"):
                st.info(forecast["recommendation"])

            with st.expander("See weekly detail"):
                display = df.copy()
                for col in ["starting_balance","expected_inflows","expected_outflows","net_flow","ending_balance"]:
                    if col in display.columns:
                        display[col] = display[col].apply(lambda x: f"${x:,.0f}")
                display.columns = [c.replace("_"," ").title() for c in display.columns]
                st.dataframe(display, use_container_width=True, hide_index=True)
    else:
        st.info("Upload your bank statements to see your cash position. Switch to **Upload My Files** in the sidebar.")


# ═══════════════════════════════════════════════════════════
#  PAGE 3: MY CREDIT
# ═══════════════════════════════════════════════════════════
elif page == "My Credit":
    st.markdown(f'<div class="top-bar"><div><div class="top-bar-title">My Credit</div><div class="top-bar-sub">What lenders see when they pull your credit &middot; {NOW}</div></div></div>', unsafe_allow_html=True)

    credit, credit_e = run_safe(parse_credit_report, DATA)
    assessment, assess_e = run_safe(assess_credit_position, DATA)

    if credit_e:
        st.error(credit_e)
    elif credit:
        # ── Personal Credit ──
        if credit.get("personal_profiles"):
            st.markdown("### Your Personal Credit")
            for p in credit["personal_profiles"]:
                fico = p["credit_score"]
                if fico >= 750: fico_desc = "Excellent — you'll get the best rates"
                elif fico >= 700: fico_desc = "Good — you qualify for most loans"
                elif fico >= 680: fico_desc = "Fair — expect higher rates"
                elif fico >= 640: fico_desc = "Below average — limited options"
                else: fico_desc = "Needs work — focus on improving before applying"

                c1, c2, c3 = st.columns(3)
                c1.metric("FICO Score", fico)
                c2.metric("Credit Card Usage", f'{p.get("revolving_utilization_pct",0):.0f}%')
                c3.metric("On-Time Payments", f'{p.get("payment_history_pct",0):.0f}%')

                st.markdown(f"**What this means:** {fico_desc}")

                with st.expander("See full details"):
                    st.markdown(f"""<div class="card"><div class="stat-grid">
                        <div class="stat-item"><div class="stat-label">Open Accounts</div><div class="stat-value">{p.get("open_tradelines","—")}</div></div>
                        <div class="stat-item"><div class="stat-label">Late Payments (30/60/90 day)</div><div class="stat-value">{p.get("late_payments_30d",0)} / {p.get("late_payments_60d",0)} / {p.get("late_payments_90d",0)}</div></div>
                        <div class="stat-item"><div class="stat-label">Credit Card Balances</div><div class="stat-value">{fmt(p.get("total_revolving_balance",0))}</div></div>
                        <div class="stat-item"><div class="stat-label">Collections</div><div class="stat-value">{p.get("collections",0)}</div></div>
                        <div class="stat-item"><div class="stat-label">Credit Limit</div><div class="stat-value">{fmt(p.get("total_revolving_limit",0))}</div></div>
                        <div class="stat-item"><div class="stat-label">Bankruptcies</div><div class="stat-value">{p.get("bankruptcies",0)}</div></div>
                        <div class="stat-item"><div class="stat-label">Oldest Account</div><div class="stat-value">{p.get("oldest_account_years","—")} years</div></div>
                        <div class="stat-item"><div class="stat-label">Recent Credit Checks</div><div class="stat-value">{p.get("recent_inquiries_6mo",0)}</div></div>
                    </div></div>""", unsafe_allow_html=True)

        st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

        # ── Business Credit ──
        if credit.get("business_profile"):
            bp = credit["business_profile"]
            st.markdown("### Your Business Credit")

            paydex = bp.get("paydex_score", 0)
            if paydex >= 80: paydex_desc = "Strong — you pay vendors on time or early"
            elif paydex >= 65: paydex_desc = "Okay — room for improvement"
            elif paydex >= 50: paydex_desc = "Slow payer — banks will notice this"
            else: paydex_desc = "Needs work — prioritize paying vendors on time"

            c1, c2, c3 = st.columns(3)
            c1.metric("Paydex Score", paydex)
            c2.metric("Years in Business", bp.get("years_in_business","—"))
            c3.metric("Payment Trend", (bp.get("payment_trend","—") or "—").replace("_"," ").title())

            st.markdown(f"**What this means:** {paydex_desc}")

            with st.expander("See full details"):
                st.markdown(f"""<div class="card"><div class="stat-grid">
                    <div class="stat-item"><div class="stat-label">Business Name</div><div class="stat-value">{bp.get("business_name","—")}</div></div>
                    <div class="stat-item"><div class="stat-label">D&B Rating</div><div class="stat-value">{bp.get("d_and_b_rating","—")}</div></div>
                    <div class="stat-item"><div class="stat-label">Industry</div><div class="stat-value">{bp.get("industry","—")}</div></div>
                    <div class="stat-item"><div class="stat-label">Avg Days Late</div><div class="stat-value">{bp.get("days_beyond_terms_avg","—")}</div></div>
                    <div class="stat-item"><div class="stat-label">Vendor Relationships</div><div class="stat-value">{bp.get("total_trade_experiences","—")}</div></div>
                    <div class="stat-item"><div class="stat-label">Tax Liens</div><div class="stat-value">{bp.get("liens",0)}</div></div>
                    <div class="stat-item"><div class="stat-label">Judgments</div><div class="stat-value">{bp.get("judgments",0)}</div></div>
                    <div class="stat-item"><div class="stat-label">UCC Filings</div><div class="stat-value">{bp.get("ucc_filings",0)}</div></div>
                </div></div>""", unsafe_allow_html=True)

        # ── Overall Assessment ──
        if assessment:
            st.markdown('<hr class="section-divider">', unsafe_allow_html=True)
            st.markdown("### Overall Credit Picture")

            rating = assessment.get("overall_credit_rating", "unknown")
            rating_plain = {
                "strong": "Strong — you're in good shape for financing",
                "fair": "Fair — some areas to improve before applying",
                "marginal": "Marginal — address the issues below first",
                "weak": "Weak — significant work needed before you'll qualify",
            }.get(rating, rating.replace("_"," ").title())

            st.markdown(f'Overall: {tag_html(rating)} — {rating_plain}', unsafe_allow_html=True)

            capacity = assessment.get("lending_capacity_estimate", "—")
            st.markdown(f'<div class="card"><div class="card-header">ESTIMATED BORROWING POWER</div><div class="card-value">{capacity}</div><div class="card-subtitle">Based on your credit profile and financial data</div></div>', unsafe_allow_html=True)

            if assessment.get("risk_factors"):
                st.markdown("### Things Lenders Will Flag")
                for rf in assessment["risk_factors"]:
                    with st.expander(rf["finding"][:80]):
                        st.markdown(f'**Severity:** {tag_html(rf["severity"])}', unsafe_allow_html=True)
                        st.markdown(f'**How it hurts you:** {rf["impact"]}')
                        st.markdown(f'**What to do:** {rf["recommendation"]}')
    else:
        st.info("Upload your credit reports to see your credit picture. Switch to **Upload My Files** in the sidebar.")


# ═══════════════════════════════════════════════════════════
#  PAGE 4: BUSINESS HEALTH
# ═══════════════════════════════════════════════════════════
elif page == "Business Health":
    st.markdown(f'<div class="top-bar"><div><div class="top-bar-title">Business Health Check</div><div class="top-bar-sub">Is your business running efficiently? &middot; {NOW}</div></div></div>', unsafe_allow_html=True)

    st.caption("Enter your numbers from your balance sheet and P&L to see how your business stacks up.")

    c1, c2 = st.columns(2)
    with c1:
        current_assets = st.number_input("Current Assets ($)", min_value=0, value=5_000_000, step=100_000,
                                          help="Cash + accounts receivable + inventory + anything you can convert to cash within a year")
        accounts_receivable = st.number_input("Accounts Receivable ($)", min_value=0, value=2_500_000, step=100_000,
                                               help="Money your customers owe you")
        annual_revenue = st.number_input("Annual Revenue ($)", min_value=0, value=24_000_000, step=1_000_000,
                                          help="Your total sales for the year")
    with c2:
        current_liabilities = st.number_input("Current Liabilities ($)", min_value=0, value=3_000_000, step=100_000,
                                               help="Bills and debts due within a year")
        accounts_payable = st.number_input("Accounts Payable ($)", min_value=0, value=1_500_000, step=100_000,
                                            help="Money you owe your vendors")
        annual_cogs = st.number_input("Annual Cost of Goods Sold ($)", min_value=0, value=18_000_000, step=1_000_000,
                                       help="What it costs to make/deliver what you sell")

    if st.button("Check My Business Health", type="primary"):
        data, err = run_safe(analyze_working_capital,
                             float(current_assets), float(current_liabilities),
                             float(annual_revenue), float(accounts_receivable),
                             float(accounts_payable), float(annual_cogs))
        if err:
            st.error(err)
        elif data:
            # Overall assessment
            assessment_status = data.get("assessment", "unknown")
            plain_assessment = {
                "strong": "Your business is financially healthy",
                "healthy": "Your business looks good — solid fundamentals",
                "moderate": "Some areas need attention",
                "weak": "There are issues to address",
                "critical": "Your business needs immediate financial attention",
            }.get(assessment_status, assessment_status.replace("_"," ").title())

            st.markdown(f'### {plain_assessment} {tag_html(assessment_status)}', unsafe_allow_html=True)
            st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

            # Key metrics with explanations
            c1, c2, c3 = st.columns(3)
            nwc = data.get("net_working_capital", 0)
            cr = data.get("current_ratio", 0)
            runway = data.get("runway_days", 0)

            c1.metric("Money Left After Bills", fmt(nwc))
            c2.metric("Bill Coverage Ratio", f'{cr:.2f}x')
            c3.metric("How Long Cash Lasts", f'{runway:.0f} days')

            # Plain-language interpretation
            if cr >= 2.0:
                st.success("You have more than enough to cover your short-term obligations. Banks love this.")
            elif cr >= 1.5:
                st.success("Healthy coverage — you can comfortably pay your bills.")
            elif cr >= 1.0:
                st.warning("You can cover your bills, but there's not much cushion. Try to build more buffer.")
            else:
                st.error("You owe more short-term than you have available. This needs attention before seeking financing.")

            st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

            c4, c5, c6 = st.columns(3)
            dso = data.get("days_sales_outstanding", 0)
            dpo = data.get("days_payable_outstanding", 0)
            ccc = data.get("cash_conversion_cycle_days", 0)

            c4.metric("Days to Get Paid", f'{dso:.0f}')
            c5.metric("Days to Pay Vendors", f'{dpo:.0f}')
            c6.metric("Cash Cycle", f'{ccc:.0f} days')

            # Cash cycle explanation
            if ccc <= 30:
                st.markdown(f"Your cash cycle is **{ccc:.0f} days** — money comes back to you quickly. That's efficient.")
            elif ccc <= 60:
                st.markdown(f"Your cash cycle is **{ccc:.0f} days** — reasonable, but there's room to speed things up.")
            else:
                st.markdown(f"Your cash cycle is **{ccc:.0f} days** — that's a long time for your money to be tied up. Consider collecting faster or negotiating longer payment terms with vendors.")

            if runway < 90:
                st.warning(f'Your cash only lasts {runway:.0f} days at current burn rate. Banks like to see at least 90 days of runway.')
