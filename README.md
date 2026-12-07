# StreamVault – Subscription Management

A beginner-friendly React + Flask full-stack membership platform demonstrating plan comparison, JWT authentication, Razorpay Test Mode checkout, server-side payment signature verification, subscription lifecycle management, billing history, premium-content authorization and optional SMTP receipts.

## Features
- Free, Bronze, Silver and Gold membership tiers.
- Registration/login with hashed passwords and JWT.
- Plan comparison and membership dashboard.
- Razorpay order creation and backend signature verification.
- Explicit local demo-payment mode when Razorpay keys are absent.
- Duplicate verification is idempotent; failed/cancelled order states are recorded.
- Paid access is checked by the backend, not by hiding frontend controls.
- Expiry reconciliation runs when membership details/content are requested.
- Billing records with invoice number, order/payment IDs, amount and status.
- Optional SMTP receipt email after verified payment.
- Watch history persists separately from subscriptions.
- Pytest API tests.

## Architecture
`frontend (React/Vite) -> REST/JSON + JWT -> backend (Flask) -> SQLAlchemy -> SQLite`

Razorpay checkout creates an order on the server. The browser opens Razorpay Checkout. The browser sends the returned order/payment/signature to Flask. Flask recomputes the HMAC SHA-256 signature using the secret key and only then activates the subscription.

## Prerequisites
- Python 3.10+
- Node.js 18+
- npm

## Run on Windows PowerShell

### 1. Backend
```powershell
cd streamvault_subscription\backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python run.py
```
Backend: http://127.0.0.1:5000/api/health

### 2. Frontend (open a second terminal)
```powershell
cd streamvault_subscription\frontend
Copy-Item .env.example .env
npm install
npm run dev
```
Frontend: http://127.0.0.1:5173

The SQLite database is created automatically on first backend startup.

## Razorpay Test Mode
1. Create/login to a Razorpay account and switch to Test Mode.
2. Create API keys in the Razorpay dashboard.
3. Put `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` in `backend/.env`.
4. Restart Flask. The frontend will open Razorpay Checkout.
5. Use Razorpay's current official test card/payment instructions from its documentation.

Do not commit `.env`. Never expose `RAZORPAY_KEY_SECRET` to React or a public repository. The no-credentials demo mode is for local feature demonstrations only and is NOT a real payment simulation or production payment method.

## Optional email receipts
Configure SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD, MAIL_FROM and SUPPORT_EMAIL in backend/.env. If SMTP is not configured, email is skipped; subscription activation still works and the backend logs email delivery errors.

## Tests
```powershell
cd backend
pytest -q
```
The tests cover health/plans, registration, demo activation, duplicate verification, and premium access denial for Free users.

## API overview
- `GET /api/health`
- `GET /api/plans`
- `POST /api/auth/register`
- `POST /api/auth/login`
- `GET /api/me`
- `POST /api/billing/order`
- `POST /api/billing/verify`
- `POST /api/billing/cancel-order`
- `GET /api/billing/history`
- `POST /api/subscription/cancel`
- `GET /api/content/premium`
- `GET|POST /api/watch-history`
- `POST /api/webhooks/razorpay`

## Data model
- `User`: account identity and password hash.
- `Plan`: code, price in paise, validity and feature list.
- `Subscription`: user, plan, start/end timestamps, status and renewal flag.
- `Payment`: invoice, amount, currency, order/payment identifiers and status.
- `WatchHistory`: viewing history independent of subscription lifecycle.

## Important scope notes
- Plan prices are sample INR values and can be edited in `backend/app/seed.py`.
- Bronze is monthly, Silver quarterly, Gold yearly. Free is a perpetual starter tier represented by a far-future expiry date.
- Renewal is manual in this version. “Turn off auto-renewal” disables renewal intent while preserving access until expiry; no recurring charge is created.
- Upgrade/downgrade is an immediate plan replacement after verified payment. Proration/refunds are not implemented.
- The included webhook endpoint verifies webhook signatures and logs events, but does not reconcile payment events into subscriptions. Checkout verification is the activation path.
- Video playback/storage is outside this subscription-focused deliverable. The premium API endpoint demonstrates server-side entitlement enforcement.
- For production, use PostgreSQL, HTTPS, secure cookie/token strategy, rate limiting, CSRF protections where applicable, webhook event persistence/reconciliation, scheduled expiry jobs, invoice PDFs, email queue/retries, audit trails and provider-side subscription APIs for true recurring billing.
