# Screenshots

All evidence screens are committed here and can be regenerated.

Application screens (throw-away seeded instance):

```powershell
python scripts/capture_screenshots.py
```

1. `01-login.png` — login page with demo accounts.
2. `02-dashboard.png` — KPIs, revenue bars, notifications.
3. `03-products.png` — product list with stock badges.
4. `04-inventory.png` — receive form + movement log.
5. `05-sale-new.png` — cart with a discount applied.
6. `06-sale-detail.png` — invoice totals (subtotal/discount/VAT/total).
7. `07-reports.png` — revenue, best sellers, category mix.
8. `08-swagger.png` — `/docs` with the OpenAPI document.

GitHub UI evidence (public repo, logged out):

```powershell
python scripts/capture_github_screenshots.py
```

9. `09-ci.png` — green GitHub Actions run with both jobs.
10. `10a-pr10-accepted.png` — accepted review thread on PR #10.
11. `10b-pr8-rejected.png` — rejected/revised review thread on PR #8.
12. `10-pr-reviews.png` — labelled composite of the two review threads.
13. `11-merge-conflict.png` — conflict-resolution note on PR #14.
14. `12-releases.png` — releases v1.0.0 and v1.0.1.

The application screens are embedded in `docs/REPORT.md` §10.3 and in
`docs/submission/StockPilot_Lab_Report.pdf`. The GitHub captures are referenced from the lab
report's Git-workflow section. Refresh the GitHub captures if the repository UI changes.
