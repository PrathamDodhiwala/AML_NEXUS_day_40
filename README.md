# AML NEXUS — Day 40

[![Watch the demo](media/poster.jpg)](media/demo.mp4)

▶ **[Watch the demo video](media/demo.mp4)**

Financial Network Intelligence Atlas. Synthetic educational compliance analysis, not a production monitoring or reporting system.

## Windows setup
Open this folder in VS Code, then run:
```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn main:app --port 8000
```
Open http://localhost:8000. No npm or credentials required.

Atlas: search customer/account IDs, select a record, click internal counterparty nodes, change the date cutoff. Top 12 counterparties shown; totals use all matching transactions, table shows latest 100. Customer evidence and closing balances are end-of-period snapshots. Due diligence uses the same directory filtered by evidence status. Cases and screening are read-only synthetic registers. Operations includes reference monthly summaries and reviewer workload. Resource lab recalculates staffing allocation and stress assumptions; mandatory reviews are never dropped. CSV exports are provided for selected source schedules. Validation compares 25,092 numerical fields; all matched. Ten HTTP endpoint smoke checks passed. Browser screenshot attempt timed out; browser interactions are not certified.

All 41 original financial files are retained in reference/. Original Python scripts are supplied for reference only; application does not run them. Financial exposure is not criminal proceeds. Documentation score measures administrative workload, not criminal risk. The original dataset has illustrative account opening dates that may postdate activity. Reference outputs, graph metrics and operational summaries are not independently audited. No ML training, community analysis, full event-level ledger validation, persistent case edits, live sanctions checks, actual regulatory reporting, authentication or production security. This is a local HTML/CSS/JavaScript + FastAPI implementation rather than the requested Next.js architecture in the handoff. Do not use with real customer data.
