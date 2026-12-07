# Project Notes for Interview Preparation

## 60-second explanation
“StreamVault is a full-stack membership management application built with React, Flask and SQLite. Users can register, compare Free, Bronze, Silver and Gold plans, purchase a paid tier through Razorpay Test Mode, and view their subscription and billing history. The backend creates payment orders and verifies Razorpay's HMAC signature before activating a plan. Premium content is protected by a backend authorization check, so changing the frontend cannot grant paid access. Payment records and subscription dates are stored in relational tables, and optional SMTP email sends a receipt after successful verification.”

## 3-minute explanation
Start with the problem: streaming/learning platforms need a safe way to sell tiered access and keep payment state consistent. Explain the React UI and its pages, then the Flask REST API. JWT authenticates requests; SQLAlchemy maps Python models to SQLite tables. A plan purchase first calls `/billing/order`. Flask finds the plan price in its own database and creates a Razorpay order, rather than trusting an amount sent by the browser. Checkout returns order ID, payment ID and signature. The backend recomputes HMAC-SHA256 with the secret and compares signatures using constant-time comparison. Only a valid signature can change the payment to paid and create a subscription. The payment row stores invoice/order/payment references and amount. Premium routes independently check active subscription status. Expiry is reconciled when account or premium access is requested. Watch history is stored separately so plan changes do not erase it. Tests cover core API flows.

## 25 interview questions and answers
1. **Why React?** Component-based UI, reusable plan cards and state-driven dashboard.
2. **Why Flask?** Lightweight Python framework suitable for a focused REST API.
3. **What is REST?** A resource-oriented HTTP API using methods such as GET and POST.
4. **What is JWT?** A signed token carrying identity claims, sent with authenticated requests.
5. **Where is the password stored?** Only a one-way Werkzeug password hash is stored.
6. **Why SQLAlchemy?** It maps Python classes to relational tables and manages queries.
7. **What is a foreign key?** A column linking a row to another table's primary key.
8. **Why store money in paise?** Integer arithmetic avoids floating-point rounding errors.
9. **How does payment verification work?** The server computes HMAC-SHA256 over `order_id|payment_id` with the Razorpay secret and compares the supplied signature.
10. **Why not trust the frontend success callback?** Browser data can be modified; the backend must verify provider proof.
11. **What is idempotency?** Repeating the same successful verification must not create another subscription.
12. **How are duplicate attempts handled?** A paid payment is returned as already processed rather than activated again.
13. **How are failed payments handled?** Invalid signatures are rejected and the payment is marked failed.
14. **What happens on checkout dismissal?** The client calls the cancellation endpoint and the order is marked cancelled when still pending.
15. **How is premium content protected?** The backend checks the user's active subscription on every protected request.
16. **What is authorization vs authentication?** Authentication establishes identity; authorization checks what that identity may access.
17. **How is expiry handled?** Expired active subscriptions are marked expired during membership/access checks; a Free account remains available.
18. **Why separate Payment and Subscription?** A payment is a financial event; a subscription is an entitlement period. They have different lifecycles.
19. **How is billing history produced?** Query a user's Payment rows ordered by creation time.
20. **How does email work?** SMTP sends an invoice summary after payment verification when credentials are configured.
21. **What are environment variables for?** Keep secrets and deployment-specific configuration outside source code.
22. **What is CORS?** A browser policy controlling which origins may call the API.
23. **How would you test it?** Flask test client exercises endpoints against an isolated in-memory SQLite database.
24. **What would you improve for production?** Persistent webhook reconciliation, scheduled expiry jobs, rate limiting, PostgreSQL, monitoring, email retries and audit logs.
25. **What are current limitations?** Renewals are manual, no proration/refunds, webhook events are verified/logged but not reconciled, and video delivery is not included.

## Honest contribution statement
“I implemented the membership-management workflow, frontend dashboard, Flask APIs, relational models, payment verification flow, access checks and tests. Razorpay checkout requires merchant Test Mode credentials; local demo mode is clearly separated for development. Email delivery requires SMTP configuration. I would describe these as configured integrations only after setting up and testing the credentials myself.”
