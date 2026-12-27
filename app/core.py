"""SOAP 1.1 adapter for the Starr core: sessions, retries, idempotent submit."""
import os, time, uuid
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
import httpx

URL = os.getenv("CORE_URL", "https://d1zpa9eaxy19y4.cloudfront.net/core")
NS = "http://starrhealth.example/core/v1"
token = None

class CoreError(Exception):
    pass

def post(op, params):
    body = "".join(f"<c:{k}>{escape(str(v))}</c:{k}>" for k, v in params.items())
    xml = (f'<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" xmlns:c="{NS}">'
           f"<s:Body><c:{op}>{body}</c:{op}></s:Body></s:Envelope>")
    r = httpx.post(URL, content=xml.encode(), timeout=20,
                   headers={"Content-Type": "text/xml; charset=utf-8", "SOAPAction": f'"{NS}/{op}"'})
    print("core", op, r.status_code)
    return r.text

def parse(text):
    return {e.tag.split("}")[-1]: (e.text or "").strip() for e in ET.fromstring(text).iter() if len(e) == 0}

def call(op, params):
    global token
    error = "no response"
    for attempt in range(4):
        try:
            if op != "Login" and not token:
                login()
            text = post(op, params if op == "Login" else {"SessionToken": token, **params})
            if "SESSION_EXPIRED" in text:
                token, error = None, "SESSION_EXPIRED"
                continue
            if "POLICY_NOT_FOUND" in text or "INVALID_REQUEST" in text:
                raise CoreError(text[:500])
            if "SYSTEM_BUSY" not in text and "Fault" not in text:
                return parse(text)
            error = text[:500]
        except (httpx.HTTPError, ET.ParseError) as e:
            error = repr(e)
        time.sleep(2 ** attempt)
    raise CoreError(error)

def login():
    global token
    token = call("Login", {"Username": os.getenv("CORE_USER", "sandbox"),
                           "Password": os.getenv("CORE_PASSWORD", "starr-sandbox")})["SessionToken"]

def policy(number):
    p = call("GetPolicy", {"PolicyNumber": number})
    plan = next((n for n in ("senior", "smart", "family") if n in p["Plan"].lower()), None)
    return {"plan": plan, "age": int(p["Age"]), "sum_insured": float(p["SumInsured"]),
            "start_date": p["FirstPolicyStartDate"][:10], "name": p.get("MemberName")}

def submit(claim_id, decision, amount, remarks):
    request_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{claim_id}:{decision}:{amount}"))
    call("SubmitClaimDecision", {"ClaimId": claim_id, "Decision": decision.upper(),
                                 "PayableAmount": amount, "Remarks": remarks, "RequestId": request_id})
    return call("GetClaimStatus", {"ClaimId": claim_id})
