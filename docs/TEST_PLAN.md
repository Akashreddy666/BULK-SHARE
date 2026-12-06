# BULK SHARE — Manual Acceptance & Security Test Plan

**Version:** 1.0  |  **Environment:** Local development or a disposable public demo with fictional data only.

## Before testing

- Run the backend and frontend in separate terminals, and keep both running.
- Use **two distinct accounts/browser profiles** for membership and privacy checks.
- Ensure `DEMO_MODE=true` is used only with isolated sample data, not actual customers.
- Keep the **Open only** checkbox cleared when looking for a group that moved beyond OPEN.
- Use browser Developer Tools (F12) to inspect failed API requests. Record a screenshot or the request's status code, not secret tokens.
- For every case record **Pass / Fail / Not tested**, and the visible error if any.

## Authentication and access

| ID | Procedure | Expected |
|---|---|---|
| AUTH-01 | Visit the home page in a private window. | Public page loads; private dashboards require sign-in. |
| AUTH-02 | Sign in using a configured real test account and correct password. | Account dashboard loads. |
| AUTH-03 | Try an incorrect password. | Sign-in fails; no session or private data is exposed. |
| AUTH-04 | Use a configured Google test account. | OAuth sign-in completes and account role is correct. |
| AUTH-05 | Log out, then reload a protected page. | Protected content is no longer available. |
| AUTH-06 | As a customer, attempt an admin-only action. | API responds 403; action is not performed. |
| AUTH-07 | Use demo personas with an isolated seeded demo database. | Only known demo personas work and actions affect demo data only. |
| AUTH-08 | Directly request a protected API without a token. | API responds 401. |

## Neighborhoods and group management

| ID | Procedure | Expected |
|---|---|---|
| GRP-01 | Create a public group named `Quality Test Group`. | Group appears in My Buying Groups and organizer overview. |
| GRP-02 | Reload the page after creating the group. | The group persists and appears for the creator. |
| GRP-03 | Open a separate customer account and join the public group. | Membership increases by one; user sees it in My Buying Groups. |
| GRP-04 | Create a private group and copy its invitation. | Uninvited users cannot discover it in public browsing. |
| GRP-05 | Join private group using a valid invite code. | Membership is created; private group becomes visible to invitee. |
| GRP-06 | Use an invalid or expired invitation. | Entry is rejected without joining. |
| GRP-07 | Close the group or select a quotation, then revisit My Buying Groups. | Group persists under its updated status; does not silently disappear. Clear Open only/search filters. |
| GRP-08 | Create/join a group in another neighborhood, then change profile neighborhood. | Group ownership/membership remains accessible; report if group vanishes. |

## Grocery lists, prices and privacy

| ID | Procedure | Expected |
|---|---|---|
| CAT-01 | Open catalog and find rice, oil, dal, sugar and flour. | Correct products, variants and pack units are listed. |
| CAT-02 | Add two packs with reference price ₹300 each. | Item Estimated Retail = **₹600**, not ₹0. |
| CAT-03 | Increase quantity to three packs. | Item Estimated Retail = **₹900** and summary updates. |
| CAT-04 | Remove one pack or delete a grocery item. | Items, totals and pack counts update correctly. |
| CAT-05 | Switch between exact-brand and flexible-brand. | Choice is saved and remains after reload. |
| CAT-06 | Try zero/negative quantities. | Invalid input is blocked or rejected by the API. |
| CAT-07 | As another member or organizer, view someone else's grocery list. | Individual items and addresses remain private; organizer sees only pooled demand. |
| CAT-08 | Add two compatible variants from separate members and check demand. | Pack quantities aggregate; distinct brands/SKUs do not merge incorrectly. |

## Quotes, confirmations and order lifecycle

| ID | Procedure | Expected |
|---|---|---|
| ORD-01 | Submit demand to sample supplier and view quote. | Quote shows accurate items, unit prices, totals and expiry. |
| ORD-02 | Select a valid quotation as organizer. | Group transitions to CONFIRMING and members are notified. |
| ORD-03 | Accept a household confirmation. | Member's choice persists after reload; group remains findable. |
| ORD-04 | Reject a member confirmation. | Recalculation occurs with one further round only. |
| ORD-05 | Have all eligible members accept and lock order. | Exactly one locked order is created; no ordinary grocery edits remain. |
| ORD-06 | Attempt to lock before everyone confirms. | Locking is refused with a clear reason. |
| ORD-07 | Fail second confirmation round. | Group purchase is cancelled; audit/order history remains accessible. |
| ORD-08 | Select an expired quote. | Old price is not silently accepted; re-quote and reconfirmation are required. |

## Demo fulfillment, usability, security

| ID | Procedure | Expected |
|---|---|---|
| OPS-01 | Simulate payment/PO placement as admin in demo mode. | Clearly marked simulation; no real charges or supplier orders. |
| OPS-02 | View household invoice. | Item sums, fees, final payable and savings reconcile correctly. |
| OPS-03 | Complete pickup or delivery simulation. | Correct household receives status; duplicate fulfillment prevented. |
| OPS-04 | Submit a damaged/missing item dispute. | Dispute appears to authorized admin and can be updated. |
| UI-01 | Use phone width (about 375px), tablet and desktop layouts. | No unwanted horizontal scrolling or hidden essential buttons. |
| UI-02 | Navigate only with keyboard. | All controls usable; focus indicators, modals and labels work. |
| UI-03 | Trigger invalid forms and failed API connection. | Clear nontechnical error; no silent action or blank screen. |
| SEC-01 | Enter ordinary HTML-looking text in a text field: `<b>Test</b>`. | Displayed safely as text where appropriate, never executed as HTML. |
| SEC-02 | Sign in as ordinary customer and attempt supplier/admin operations. | Backend denies access; hiding UI alone is not sufficient. |
| SEC-03 | Inspect network requests in browser DevTools. | HTTPS on public site, no credentials in query strings, no sensitive data in public responses. |
| SEC-04 | Verify production environment settings with project owner. | Generated demo JWT secret; demo data segregated from real records; no service keys in frontend. |

## Automated checks (run from project root in separate terminals)

```powershell
cd backend
python -m pytest -q
```

```powershell
cd frontend
npm ci
npm run test
npm run build
```

End-to-end tests require Playwright's browser installation and a running app:

```powershell
cd frontend
npx playwright install chromium
npm run test:e2e
```

**Passing automated checks is necessary but not proof of complete security.**
Before any real-money or real-data launch, conduct an independent application-security assessment, secret scanning, authorization review, backups and recovery testing, and validate the production Supabase JWT signing-key/issuer/audience configuration.

## How to report a failing case

Record the ID, steps taken, expected result, actual result, which test account you used, browser/device, and any *redacted* error. Never share passwords, JWTs, API keys or real customer information.
