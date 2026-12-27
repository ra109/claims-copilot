from app.rules import adjudicate

PLAN = {"waiting_days": {"initial": 30}, "non_payable": ["admin"], "room_cap_per_day": 5000,
        "proportion_exempt": ["pharmacy"], "sub_limits": {}, "copay_pct": 20, "copay_from_age": 0,
        "cite": {"waiting": "w", "non_payable": "5.1", "room": "r", "sub_limit": "s"}}
M = {"start_date": "2020-01-01", "age": 65}

def claim(a, d, amt=50000, cat="procedure"):
    return {"admission_date": a, "discharge_date": d, "line_items": [{"amount": amt, "category": cat}]}

def test_non_network_cap():
    assert adjudicate(claim("2027-01-01", "2027-01-03"), PLAN, M, False)["payable_amount"] == 35000

def test_before_cutoff():
    assert adjudicate(claim("2026-12-31", "2027-01-02"), PLAN, M, False)["payable_amount"] == 40000

def test_daycare():
    r = adjudicate(claim("2027-02-01", "2027-02-01", 10000, "room"), PLAN, M, True)
    assert (r["claim_type"], r["payable_amount"]) == ("daycare", 8000)

def test_old_same_day_is_inpatient():
    assert adjudicate(claim("2026-06-01", "2026-06-01"), PLAN, M, True)["claim_type"] == "inpatient"

def test_daycare_non_network():
    assert adjudicate(claim("2027-03-01", "2027-03-01"), PLAN, M, False)["payable_amount"] == 35000
