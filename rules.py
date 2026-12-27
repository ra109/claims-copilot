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
    wait = plan["waiting_days"].get((f.get("condition") or "").lower(), plan["waiting_days"]["initial"])
    if not f.get("accident") and (adm - date.fromisoformat(member["start_date"])).days < wait:
        for x in lines:
            x["payable"] = 0
            x["reasons"].append(f"Waiting period {wait} days [{plan['cite']['waiting']}]")
        return done("reject", 0)
    for x in lines:
        if x.get("category") in plan["non_payable"]:
            x["payable"] = 0
            x["reasons"].append(f"Non-payable [{plan['cite']['non_payable']}]")
    rooms = [x for x in lines if x.get("category") == "room"]
    cap = plan["room_cap_per_day"]
    if kind == "inpatient" and cap and rooms:
        billed = sum(x["amount"] for x in rooms)
        allowed = cap * max((dis - adm).days, 1)
        if billed > allowed:
            ratio = allowed / billed
            for x in lines:
                if x["payable"] and x.get("category") not in plan["proportion_exempt"]:
                    x["payable"] *= ratio
                    x["reasons"].append(f"Room rent proportion {ratio:.2f} [{plan['cite']['room']}]")
    total = sum(x["payable"] for x in lines)
    limit = plan["sub_limits"].get((f.get("condition") or "").lower())
    if limit and total > limit:
        for x in lines:
            x["payable"] *= limit / total
            x["reasons"].append(f"Sub-limit {limit} [{plan['cite']['sub_limit']}]")
        total = limit
    pct = plan["copay_pct"] if member["age"] >= plan["copay_from_age"] else 0
    if adm >= CUTOFF and not network:
        pct = min(pct + 15, 30)
    for x in lines:
        x["payable"] = round(x["payable"] * (1 - pct / 100), 2)
        if pct:
            x["reasons"].append(f"Co-pay {pct}%")
        x["reasons"] = x["reasons"] or ["Payable in full"]
    total = total * (1 - pct / 100)
    billed = sum(x["amount"] for x in lines)
    return done("reject" if total <= 0 else "approve" if total >= billed - 1 else "partial", total)
