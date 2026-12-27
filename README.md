# Claims Copilot
## Run
`pip install -r requirements.txt`, set the variables in `.env.example`, then `uvicorn app.main:app`. Tests: `python -m pytest`.
Fill `policies.json` from the policy PDFs: `members[policy_number] = {plan,start_date,age}`; `plans[name]` uses the shape of `PLAN` in the tests.
## Status
Done: test hook, extraction, rules with M7, fraud flags, retries, unit tests.
Not done: SOAP adapter, officer workbench, LLM clause reasoning, persistence, audit log, gold-set evals, pilot plan.
## AI usage log
Claude generated the initial code and documents. (Add what you changed and checked.)
