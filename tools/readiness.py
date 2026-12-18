"""Loan Readiness Score — the 0-100 financing readiness score behind the Credit Analysis web app.

Pure function over the other tools' outputs: no I/O, no side effects. Scoring mirrors smb_app.py,
with one fix: covenant *warnings* (no breach) now earn 60/100 for Existing Debt instead of 0.
"""
import math

DISCLAIMER = ("Estimate based on common bank lending criteria. Advisory only, not a lending decision; "
              "each lender sets its own standards.")

RATING_TEXT = {
    "strong": "Strong: likely to qualify for most bank financing.",
    "fair": "Fair: financing is possible; fixing the top items will improve terms.",
    "needs_work": "Needs work: fix the top items before applying to a bank.",
    "not_ready": "Not ready yet: focus on the top items; consider SBA microloans or community lenders meanwhile.",
}

BRING_TO_BANK = [
    ("3 years of business tax returns", "Every lender will ask for these"),
    ("3 years of personal tax returns", "Needed for the personal guaranty all small business loans require"),
    ("Year-to-date profit & loss statement", "Shows how the business is doing this year"),
    ("Current balance sheet", "Shows what you own vs. what you owe"),
    ("Accounts receivable aging", "Who owes you money and how old those invoices are"),
    ("Accounts payable aging", "What you owe and your payment patterns"),
    ("List of all existing debts", "Every loan, line of credit, and lease with balances and monthly payments"),
    ("Personal financial statement", "Your personal assets and debts; the bank will give you their form"),
    ("Business plan or use-of-funds", "What the money is for and how it helps the business"),
    ("6 months of bank statements", "Shows your real cash flow patterns"),
    ("Business licenses and formation docs", "Articles of incorporation, LLC operating agreement, etc."),
]

PRIORITY_ORDER = ["Personal Credit", "Business Credit", "Cash Position", "Existing Debt",
                  "Working Capital", "Documentation"]


def _money(v: float) -> str:
    return f"${v:,.2f}"


def _personal(credit):
    s, f, a = 0, [], []
    if credit and credit.get("personal_profiles"):
        p = credit["personal_profiles"][0]
        fico = p.get("credit_score", 0)
        util = p.get("revolving_utilization_pct", 100)
        derogs = p.get("derogatory_marks", 0)
        lates = p.get("late_payments_30d", 0) + p.get("late_payments_60d", 0) + p.get("late_payments_90d", 0)
        if fico >= 750: s += 40; f.append(f"FICO {fico}: excellent, qualifies for the best rates")
        elif fico >= 700: s += 30; f.append(f"FICO {fico}: good, qualifies for most bank loans")
        elif fico >= 680: s += 20; f.append(f"FICO {fico}: okay, but expect higher interest rates")
        elif fico >= 640: s += 10; f.append(f"FICO {fico}: below what most banks want (680+)"); a.append("Raise FICO above 680: pay down credit cards and dispute any errors on the report")
        else: f.append(f"FICO {fico}: limits options to SBA microloans or secured lending"); a.append("Hold off on applying until FICO improves above 640")

        if util <= 20: s += 25; f.append(f"Credit card usage {util:.0f}%: excellent")
        elif util <= 30: s += 20; f.append(f"Credit card usage {util:.0f}%: good")
        elif util <= 50: s += 10; f.append(f"Credit card usage {util:.0f}%: banks want this under 30%"); a.append(f"Pay down credit card balances to get usage under 30% (currently {util:.0f}%)")
        else: f.append(f"Credit card usage {util:.0f}%: too high, will hurt the application"); a.append(f"Get credit card usage from {util:.0f}% down to under 30% before applying")

        if lates == 0 and derogs == 0: s += 25; f.append("Clean payment history: no late payments or negative marks")
        elif lates <= 1 and derogs == 0: s += 15; f.append(f"{lates} late payment on record")
        else:
            if lates > 0: f.append(f"{lates} late payments on record")
            if derogs > 0: f.append(f"{derogs} negative mark(s) on credit"); a.append("Try to get negative marks removed: call the creditor and negotiate a pay-for-delete agreement")

        inq = p.get("recent_inquiries_6mo", 0)
        if inq <= 2: s += 10
        elif inq <= 4: s += 5; f.append(f"{inq} recent credit checks: banks may read this as credit-seeking")
        else: f.append(f"{inq} recent credit checks: stop applying for credit until ready"); a.append("Don't apply for any new credit for 6 months before the loan application")
    else:
        f.append("No personal credit data provided")
        a.append("Provide the owner's credit report for a complete readiness score")
    return s, f, a


def _business(credit):
    s, f, a = 0, [], []
    if credit and credit.get("business_profile"):
        bp = credit["business_profile"]
        paydex = bp.get("paydex_score", 0)
        yrs = bp.get("years_in_business", 0)
        dbt = bp.get("days_beyond_terms_avg", 99)
        liens = bp.get("liens", 0)
        judgments = bp.get("judgments", 0)
        if paydex is None:
            f.append("Paydex not provided"); a.append("Pull the business credit report (D&B Paydex or Experian) so a lender's view of vendor payments can be scored")
        elif paydex >= 80: s += 35; f.append(f"Paydex {paydex}: strong, pays vendors on time or early")
        elif paydex >= 65: s += 20; f.append(f"Paydex {paydex}: okay, but banks like 80+"); a.append("Pay vendors faster to push Paydex above 80")
        elif paydex >= 50: s += 10; f.append(f"Paydex {paydex}: shows slow payment to vendors"); a.append(f"A Paydex of {paydex} tells banks the business pays late; make paying vendors on time a priority")
        else: f.append(f"Paydex {paydex}: a red flag for lenders"); a.append("Pay every vendor on time for the next 6 months to rebuild the Paydex score")

        if yrs >= 5: s += 25; f.append(f"{yrs} years in business: established track record")
        elif yrs >= 2: s += 15; f.append(f"{yrs} years in business: meets the minimum for most bank loans")
        elif yrs >= 1: s += 5; f.append(f"Only {yrs} year(s) in business: many lenders want 2+"); a.append("Consider SBA microloans, which work with newer businesses")
        else: f.append("Less than 1 year in business: most banks won't lend yet"); a.append("Build more operating history; look into SBA microloans or community development lenders")

        if dbt is None: pass
        elif dbt <= 10: s += 20; f.append(f"Paying vendors {dbt:.0f} days beyond terms: on time")
        elif dbt <= 30: s += 10; f.append(f"Paying vendors {dbt:.0f} days late on average"); a.append("Catch up on vendor payments; 30+ days late shows up on business credit")
        else: f.append(f"Paying vendors {dbt:.0f} days late: this will concern lenders"); a.append(f"Paying {dbt:.0f} days late on average; make this the top priority to fix")

        if liens > 0: s = max(s - 15, 0); f.append(f"{liens} tax lien(s) on file: banks check for these"); a.append("Resolve tax liens before applying; this is often a deal-breaker")
        if judgments > 0: s = max(s - 15, 0); f.append(f"{judgments} judgment(s) against the business"); a.append("Clear any legal judgments before approaching a lender")
    else:
        f.append("No business credit data provided")
        a.append("Provide the business credit report (D&B or Experian) for a complete assessment")
    return s, f, a


def _cash(cash, forecast):
    s, f, a = 0, [], []
    if cash:
        total = cash.get("total_balance", 0)
        accts = cash.get("accounts", [])
        if total >= 500_000: s += 50; f.append(f"Total cash {_money(total)}: strong position")
        elif total >= 100_000: s += 35; f.append(f"Total cash {_money(total)}: solid")
        elif total >= 25_000: s += 15; f.append(f"Total cash {_money(total)}: banks want to see more reserves"); a.append("Build cash reserves; banks want to see the business can handle a slow month")
        else: f.append(f"Only {_money(total)} in cash: this will concern lenders"); a.append("Build more cash before applying; banks want 3+ months of operating expenses saved")

        if len(accts) >= 2: s += 15; f.append(f"{len(accts)} bank accounts: shows financial organization")
        elif len(accts) == 1: s += 5; f.append("Single bank account")

        if forecast and forecast.get("projections"):
            ending = [p.get("ending_balance", 0) for p in forecast["projections"]]
            if all(e > 0 for e in ending):
                s += 35; f.append("Cash stays positive for the next 90 days: good sign")
            elif any(e <= 0 for e in ending):
                f.append("Cash could run negative in the next 90 days"); a.append("Fix cash flow before applying; running out of cash is the #1 reason banks say no")
            else:
                s += 15
        else:
            f.append("No transaction history provided, so the 90-day cash forecast was skipped")
    else:
        f.append("No bank account data provided")
        a.append("Provide bank account balances (and ideally transaction history) to check the cash position")
    return s, f, a


def _working_capital(wc):
    s, f, a = 0, [], []
    if wc:
        cr = wc.get("current_ratio", 0)
        dso = wc.get("days_sales_outstanding", 0)
        ccc = wc.get("cash_conversion_cycle_days", 0)
        runway = wc.get("runway_days", 0)
        if cr >= 2.0: s += 35; f.append(f"Current ratio {cr:.2f}x: easily covers short-term bills")
        elif cr >= 1.5: s += 25; f.append(f"Current ratio {cr:.2f}x: healthy")
        elif cr >= 1.2: s += 15; f.append(f"Current ratio {cr:.2f}x: a little tight"); a.append("Get the current ratio above 1.5x by paying down short-term debts")
        elif cr >= 1.0: s += 5; f.append(f"Current ratio {cr:.2f}x: banks prefer at least 1.25x"); a.append(f"A {cr:.2f}x ratio barely covers the bills; build up current assets")
        else: f.append(f"Current ratio {cr:.2f}x: owes more short-term than it has"); a.append("Fix negative working capital before applying; this blocks most financing")

        if dso <= 30: s += 25; f.append(f"Getting paid in {dso:.0f} days on average: fast collections")
        elif dso <= 45: s += 15; f.append(f"Getting paid in {dso:.0f} days: reasonable")
        elif dso <= 60: s += 5; f.append(f"Taking {dso:.0f} days to collect: banks see this as slow"); a.append("Speed up collections; offer 2% discounts for paying within 10 days")
        else: f.append(f"Taking {dso:.0f} days to collect: this is a problem"); a.append(f"Customers take {dso:.0f} days to pay; tighten payment terms now")

        if ccc <= 30: s += 20; f.append(f"Cash cycle {ccc:.0f} days: money flows back quickly")
        elif ccc <= 60: s += 10; f.append(f"Cash cycle {ccc:.0f} days: moderate")
        else: f.append(f"Cash cycle {ccc:.0f} days: money is tied up too long"); a.append("Shorten the cash cycle: collect faster and negotiate longer supplier terms")

        if math.isinf(runway):
            s += 20; f.append("Runway not measurable (no revenue or cost figures given)")
        elif runway >= 180: s += 20; f.append(f"{runway:.0f} days of runway: comfortable buffer")
        elif runway >= 90: s += 10; f.append(f"{runway:.0f} days of runway: adequate")
        else: f.append(f"Only {runway:.0f} days of runway: banks want 90+ days"); a.append(f"Build runway from {runway:.0f} to at least 90 days before applying")
    else:
        f.append("Working capital figures not provided")
        a.append("Provide current assets, current liabilities, revenue, receivables, payables and cost of goods for a more accurate score")
    return s, f, a


def _debt(cov):
    s, f, a = 0, [], []
    if cov and cov.get("no_existing_loans"):
        s = 100; f.append("No existing business loans: no covenants or prior lender terms to worry about")
    elif cov:
        breaches = cov.get("breaches", 0)
        warnings = cov.get("warnings", 0)
        overall = cov.get("overall_status", "unknown")
        if breaches > 0:
            f.append(f"{breaches} covenant breach(es): this will likely block new financing")
            a.append("Resolve all existing loan violations before applying for anything new")
        elif warnings > 0 or overall == "warning":
            s = 60; f.append(f"Compliant, but {warnings} covenant(s) close to the limit: a new lender will ask about these")
            a.append("Get more headroom on existing loan covenants before taking on new debt")
        elif overall == "compliant":
            s = 100; f.append("All existing loan agreements are in good standing")
    else:
        s = 70
        f.append("No existing loan data provided; that's not necessarily bad")
    return s, f, a


def compute_readiness(credit=None, cash=None, forecast=None, working_capital=None, covenants=None) -> dict:
    """Score loan readiness 0-100 from the outputs of the other TreasuryOS tools (any may be None)."""
    cats = {}
    for name, weight, (s, f, a) in [
        ("Personal Credit", 0.25, _personal(credit)),
        ("Business Credit", 0.20, _business(credit)),
        ("Cash Position", 0.20, _cash(cash, forecast)),
        ("Working Capital", 0.15, _working_capital(working_capital)),
        ("Existing Debt", 0.10, _debt(covenants)),
    ]:
        cats[name] = {"score": s, "weight": weight, "findings": f, "actions": a}

    checklist = {
        "Bank statements": cash is not None,
        "Personal credit report": bool(credit and credit.get("personal_profiles")),
        "Business credit report": bool(credit and credit.get("business_profile")),
        "Existing debt schedule": covenants is not None,
        "Working capital data": working_capital is not None,
    }
    have = sum(checklist.values())
    missing = [k for k, v in checklist.items() if not v]
    cats["Documentation"] = {
        "score": int(have / len(checklist) * 100), "weight": 0.10,
        "findings": [f"{have} of {len(checklist)} key documents provided"],
        "actions": [f"Still needed: {', '.join(missing)}"] if missing else [],
    }

    overall = min(sum(c["score"] * c["weight"] for c in cats.values()), 100)
    rating = ("strong" if overall >= 75 else "fair" if overall >= 55
              else "needs_work" if overall >= 35 else "not_ready")

    categories = []
    for name, c in cats.items():
        categories.append({
            "category": name, "score": c["score"], "weight_pct": int(c["weight"] * 100),
            "points": round(c["score"] * c["weight"], 1),
            "status": "strong" if c["score"] >= 70 else "fair" if c["score"] >= 40 else "weak",
            "findings": c["findings"], "actions": c["actions"],
        })

    actions = [{"category": n, "action": act, "category_score": cats[n]["score"]}
               for n in PRIORITY_ORDER for act in cats[n]["actions"]]
    actions.sort(key=lambda x: x["category_score"])
    top_actions = [{"priority": i, "category": x["category"], "action": x["action"]}
                   for i, x in enumerate(actions[:8], 1)]

    # ── Loan products ──
    fico = credit["personal_profiles"][0].get("credit_score", 0) if credit and credit.get("personal_profiles") else 0
    bp = credit.get("business_profile") if credit else None
    paydex = bp.get("paydex_score", 0) if bp else 0
    yrs = bp.get("years_in_business", 0) if bp else 0
    total_cash = cash.get("total_balance", 0) if cash else 0
    has_breach = covenants.get("breaches", 0) > 0 if covenants else False

    loans = []
    if fico >= 680 and yrs >= 2 and not has_breach:
        loans.append({"product": "Bank Line of Credit", "likelihood": "strong",
                      "typical_rate": "Prime + 1-3%" if fico >= 720 else "Prime + 2-5%",
                      "detail": "Revolving credit for day-to-day expenses; draw what you need and pay interest only on what you use."})
    elif fico >= 640:
        loans.append({"product": "Bank Line of Credit", "likelihood": "fair", "typical_rate": "Prime + 3-6%",
                      "detail": "Possible, but likely needs collateral or a co-signer given the credit profile."})
    if fico >= 640 and yrs >= 1:
        loans.append({"product": "SBA 7(a) Loan", "likelihood": "strong" if fico >= 680 else "fair",
                      "typical_rate": "SBA cap: Prime + 3% (over $350K) to Prime + 6.5% ($50K or less)",
                      "detail": "Government-backed loan up to $5M with longer repayment terms. Takes 2-3 months but usually beats conventional rates. "
                                "Since March 2026 the business must be 100% owned by U.S. citizens or U.S. nationals living in the U.S."})
    loans.append({"product": "SBA Microloan", "likelihood": "strong", "typical_rate": "About 8-13%",
                  "detail": "Up to $50K from nonprofit lenders. Good for newer businesses or those still building credit. "
                            "Since April 2026 the business must be 100% owned by U.S. citizens or U.S. nationals."})
    if fico >= 600:
        loans.append({"product": "Equipment Financing", "likelihood": "strong" if fico >= 680 else "fair",
                      "typical_rate": "5-15%",
                      "detail": "Borrow to buy equipment; the equipment is the collateral, which makes it easier to qualify."})
    if total_cash > 0:
        loans.append({"product": "Invoice Financing", "likelihood": "fair", "typical_rate": "1-5% per invoice",
                      "detail": "Sell unpaid invoices for immediate cash. The lender looks at your customers' credit, not yours."})
    if fico >= 700 and yrs >= 3 and not has_breach:
        loans.append({"product": "Term Loan", "likelihood": "strong", "typical_rate": "Prime + 1-4%",
                      "detail": "A fixed amount with a fixed repayment schedule. Best for specific investments like expansion or real estate."})

    report_dates = []
    if credit:
        report_dates += [p.get("report_date") for p in credit.get("personal_profiles", []) if p.get("report_date")]
        if bp and bp.get("report_date"): report_dates.append(bp["report_date"])

    if missing:
        note = (f"Incomplete: {len(missing)} of {len(checklist)} inputs missing ({', '.join(missing)}). "
                "Missing inputs score as zero, so this understates readiness; provide them for a true score.")
    else:
        note = "Complete: all five key inputs were provided."

    return {
        "score": round(overall),
        "rating": rating,
        "summary": RATING_TEXT[rating],
        "completeness": note,
        "categories": categories,
        "top_actions": top_actions,
        "loan_options": loans,
        "bring_to_bank": [{"document": d, "why": w} for d, w in BRING_TO_BANK],
        "missing_inputs": missing,
        "credit_report_dates": report_dates,
        "disclaimer": DISCLAIMER,
    }


LOAN_STATUS = {
    "none": {"no_existing_loans": True, "overall_status": "none", "breaches": 0, "warnings": 0},
    "current": {"overall_status": "compliant", "breaches": 0, "warnings": 0},
    "near_limit": {"overall_status": "warning", "breaches": 0, "warnings": 1},
    "in_breach": {"overall_status": "breach", "breaches": 1, "warnings": 0},
}


def quick_inputs(fico_score=None, credit_card_utilization_pct=None, late_payments_last_2_years=None,
                 recent_credit_inquiries=None, years_in_business=None, paydex_score=None,
                 days_late_paying_vendors=None, tax_liens_or_judgments=None, cash_on_hand=None,
                 number_of_bank_accounts=None, existing_loan_status=None):
    """Turn numbers a business owner states in conversation into the shapes compute_readiness reads.
    Returns (credit, cash, covenants) pieces, each None if not given."""
    personal = None
    if fico_score is not None:
        personal = {"borrower_name": "Owner (self-reported)", "credit_score": int(fico_score),
                    "revolving_utilization_pct": float(credit_card_utilization_pct) if credit_card_utilization_pct is not None else 100.0,
                    "late_payments_30d": int(late_payments_last_2_years or 0), "late_payments_60d": 0, "late_payments_90d": 0,
                    "derogatory_marks": 0, "recent_inquiries_6mo": int(recent_credit_inquiries or 0),
                    "report_date": "self-reported"}
    business = None
    if years_in_business is not None:
        lj = int(tax_liens_or_judgments or 0)
        business = {"business_name": "Business (self-reported)", "report_date": "self-reported",
                    "years_in_business": float(years_in_business),
                    "paydex_score": int(paydex_score) if paydex_score is not None else None,
                    "days_beyond_terms_avg": float(days_late_paying_vendors) if days_late_paying_vendors is not None else None,
                    "liens": lj, "judgments": 0}
    credit = None
    if personal or business:
        credit = {"personal_profiles": [personal] if personal else [], "business_profile": business}
    cash = None
    if cash_on_hand is not None:
        n = max(int(number_of_bank_accounts or 1), 1)
        cash = {"total_balance": float(cash_on_hand), "accounts": [{} for _ in range(n)]}
    covenants = None
    if existing_loan_status in LOAN_STATUS:
        covenants = dict(LOAN_STATUS[existing_loan_status])
    return credit, cash, covenants


def score_loan_readiness(data_dir: str, current_assets: float = 0.0, current_liabilities: float = 0.0,
                         annual_revenue: float = 0.0, accounts_receivable: float = 0.0,
                         accounts_payable: float = 0.0, annual_cogs: float = 0.0, **quick) -> dict:
    """Run the underlying tools on data_dir and score loan readiness. Missing inputs lower the score
    and are listed in missing_inputs; they never raise."""
    from tools.aggregator import get_cash_position
    from tools.forecaster import forecast_cash_position
    from tools.covenant_monitor import monitor_debt_covenants
    from tools.credit_parser import parse_credit_report
    from tools.working_capital import analyze_working_capital

    def safe(fn, *a):
        try:
            return fn(*a)
        except Exception:
            return None

    credit = safe(parse_credit_report, data_dir)
    if credit and not credit.get("personal_profiles") and not credit.get("business_profile"):
        credit = None
    wc = None
    if current_assets > 0 and current_liabilities > 0:
        wc = safe(analyze_working_capital, current_assets, current_liabilities, annual_revenue,
                  accounts_receivable, accounts_payable, annual_cogs)
    cash = safe(get_cash_position, data_dir)
    covenants = safe(monitor_debt_covenants, data_dir)
    q_credit, q_cash, q_cov = quick_inputs(**quick)
    self_reported = []
    if credit is None and q_credit is not None:
        credit = q_credit; self_reported.append("credit")
    if cash is None and q_cash is not None:
        cash = q_cash; self_reported.append("cash")
    if covenants is None and q_cov is not None:
        covenants = q_cov; self_reported.append("existing loans")
    result = compute_readiness(
        credit=credit,
        cash=cash,
        forecast=safe(forecast_cash_position, data_dir, 90),
        working_capital=wc,
        covenants=covenants,
    )
    if self_reported:
        result["self_reported"] = self_reported
        result["completeness"] += (" Based partly on self-reported figures (" + ", ".join(self_reported) +
                                   "); unstated late payments, negative marks and liens are assumed to be none. "
                                   "A lender will verify with credit reports and bank statements.")
    return result
