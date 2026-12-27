import json
from app.rules import adjudicate

P = json.load(open("policies.json"))["plans"]
M = {"start_date": "2020-01-01", "age": 65, "sum_insured": 500000}

def claim(a, d, items, **kw):
    return dict(admission_date=a, discharge_date=d, line_items=[{"category": c, "amount": v} for c, v in items], **kw)

def pay(plan, f, net=True, m=M):
    return adjudicate(f, P[plan], m, net)["payable_amount"]

def test_proportionate():
    f = claim("2026-06-01", "2026-06-03", [("room", 20000), ("surgeon", 40000), ("pharmacy", 10000)])
    assert pay("senior", f) == 32000

def test_smart_room_from_sum_insured():
    assert pay("smart", claim("2026-06-01", "2026-06-03", [("room", 20000)])) == 9000

def test_cataract_then_copay():
    f = claim("2026-06-01", "2026-06-02", [("surgeon", 80000)], condition="cataract")
    assert pay("senior", f) == 24000

def test_specific_waiting():
    f = claim("2026-06-01", "2026-06-03", [("surgeon", 100)], condition="kidney_stones")
    assert pay("family", f, m=dict(M, start_date="2025-01-01")) == 0

def test_non_network_cap():
    assert pay("senior", claim("2027-01-01", "2027-01-03", [("surgeon", 50000)]), False) == 35000

def test_before_cutoff():
    assert pay("senior", claim("2026-12-31", "2027-01-02", [("surgeon", 50000)]), False) == 40000

def test_daycare_no_room_cap():
    r = adjudicate(claim("2027-02-01", "2027-02-01", [("room", 10000)]), P["senior"], M, True)
    assert (r["claim_type"], r["payable_amount"]) == ("daycare", 8000)
