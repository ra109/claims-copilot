"""Deterministic adjudication. No LLM here."""
from datetime import date

CUTOFF = date(2027, 1, 1)

def claim_type(adm, dis, summary):
    s = (summary or "").lower()
    if adm >= CUTOFF and (adm == dis or "day care" in s or "day-care" in s):
        return "daycare"
    return "inpatient"

def adjudicate(f, plan, member, network):
    adm, dis = date.fromisoformat(f["admission_date"]), date.fromisoformat(f["discharge_date"])
    kind = claim_type(adm, dis, f.get("summary_text"))
    lines = [dict(x, payable=float(x["amount"]), reasons=[]) for x in f["line_items"]]
    def done(decision, amount):
        return {"claim_type": kind, "decision": decision, "payable_amount": round(amount, 2), "lines": lines}
    if not plan or not member or not lines:
        return done("query", 0)
    cond = f.get("condition") or "other"
    start, c = date.fromisoformat(member["start_date"]), plan["cite"]
    why = None
    if cond in plan["specific_conditions"] and (adm.year - start.year) * 12 + adm.month - start.month - (adm.day < start.day) < 24:
        why = f"24-month waiting period [{c['specific']}]"
    elif not f.get("accident") and (adm - start).days < 30:
        why = f"30-day initial waiting period [{c['initial']}]"
    if why:
        for x in lines:
            x["payable"], x["reasons"] = 0, [why]
        return done("reject", 0)
    for x in lines:
        if any(w in (x.get("desc") or "").lower() for w in plan["non_payable"]):
            x["payable"] = 0
            x["reasons"].append(f"Non-payable [{c['non_payable']}]")
    ratios = {}
    if kind == "inpatient":
        for kindname in ("room", "icu"):
            rows = [x for x in lines if x.get("category") == kindname and x["payable"]]
            if not rows:
                continue
            cap = plan.get(kindname + "_cap")
            if not cap:
                if not member.get("sum_insured"):
                    return done("query", 0)
                cap = member["sum_insured"] * plan[kindname + "_pct"] / 100
            billed_rent = sum(x["amount"] for x in rows)
            allowed = cap * sum(x.get("days") or max((dis - adm).days, 1) for x in rows)
            if billed_rent > allowed:
                ratios[kindname] = allowed / billed_rent
                for x in rows:
                    x["payable"] *= ratios[kindname]
                    x["reasons"].append(f"Room rent limit {cap:.0f}/day [{c['room']}]")
    ratio = ratios.get("room") or ratios.get("icu")
    if ratio:
        for x in lines:
            if x["payable"] and x.get("category") in ("nursing", "doctor", "surgeon", "anaesthetist", "ot"):
                x["payable"] *= ratio
                x["reasons"].append(f"Proportionate deduction {ratio:.2f} [{c['proportion']}]")
    total = sum(x["payable"] for x in lines)
    limit = plan["cataract_limit"] * (f.get("eyes") or 1) if cond == "cataract" else None
    if limit and total > limit:
        for x in lines:
            x["payable"] *= limit / total
            x["reasons"].append(f"Cataract sub-limit {limit} [{c['sub_limit']}]")
        total = limit
    pct = plan["copay_pct"] if member["age"] >= plan["copay_from_age"] else 0
    if adm >= CUTOFF and not network:
        pct = min(pct + 15, 30)
    for x in lines:
        x["payable"] = round(x["payable"] * (1 - pct / 100), 2)
        if pct:
            x["reasons"].append(f"Co-pay {pct}% [{c['copay']}]")
        x["reasons"] = x["reasons"] or ["Payable in full"]
    total = total * (1 - pct / 100)
    billed = sum(x["amount"] for x in lines)
    minor = all(x["payable"] == x["amount"] or x["reasons"][0].startswith("Non-payable") for x in lines) and total >= 0.95 * billed
    return done("reject" if total <= 0 else "approve" if minor else "partial", total)
