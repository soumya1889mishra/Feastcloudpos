# FeastCloud OS — Staff-First AI Multilingual Restaurant Operating System

## Original Problem Statement
Build a Staff-First AI Multilingual Restaurant Operating System for feastcloud.in — a commercial-grade multi-format Restaurant OS (not just POS). Every staff member knows the next task in their own language, with AI turning voice + photos into clean operational data.

## Brand
- Colors from feastcloud.in: primary vermilion `#e74c3c`, accent orange `#ff6b35`, slate `#2c3e50`
- Product name: **FeastCloud OS**, tagline: "Every staff member. Every language. Every task."

## User Personas
Owner · Manager · Head Chef · Cashier · Cleaner · Helper · Storekeeper (each has tailored nav & UX)

## Implemented (v1.1 — 2026-02-07)
### Core
- ✅ **JWT auth** — 7 role-based demo accounts (password `demo1234`)
- ✅ **Trilingual UI** — English + हिन्दी + தமிழ் (menu, task titles, all UI strings)
- ✅ **Role-based Task Feed** with priority + station tags
- ✅ **POS with real payment flow** — discount %, GST rates (0/5/12/18), split payment method (Cash / UPI / Card), customer loyalty credit
- ✅ **KDS (dark mode)** — live tickets, elapsed timer, overdue indicator, station tag, status advancement
- ✅ **Inventory** — reorder-level alerts, +/- adjustment, auto-increment on GRN
- ✅ **Recipes** — multilingual SOP cards with steps + ingredients
- ✅ **Attendance** — check-in/out with computed hours

### Business modules (v1.1 additions)
- ✅ **Procurement** — Vendors (4 seeded), Purchase Orders (auto-numbered PO-2026-####), GRN receipt with automatic inventory replenishment
- ✅ **CRM & Loyalty** — Customer profiles (visits/spend/points), Feedback capture (1-5 stars + comment), loyalty auto-credit on payment
- ✅ **Payroll** — Attendance-based gross calculation, PF (12%) + ESI (0.75%) deductions, net payable, CSV export
- ✅ **Aggregator ingest** — POST /api/aggregator/order stub for Swiggy/Zomato push

### AI (all via Emergent Universal LLM Key)
- ✅ **Voice FAB** (universal, floating, all pages) — MediaRecorder → OpenAI Whisper (STT, multilingual) → Claude Sonnet 4.6 → structured JSON action (GRN / wastage / stock_count / 86_item / task_complete / note)
- ✅ Save any AI action as a task in one tap

### Owner Dashboard
- Revenue today, orders today, task completion, low-stock count
- 7-day revenue trend line chart, orders by status bar chart, low-stock alert list

## Tech Stack
- Backend: FastAPI + MongoDB (motor), JWT, bcrypt, emergentintegrations
- Frontend: React 19, Tailwind, shadcn/ui, Recharts, Sonner
- AI: `whisper-1` (STT), `anthropic/claude-sonnet-4-6` (parse)

## Test Results
- iteration_2.json: Backend **14/14 pass**, Frontend **100% critical flows pass**
- No critical bugs; minor a11y warning (DialogDescription) non-blocking

## Backlog
### P0 next
- Aggregator sync for Swiggy/Zomato (real webhooks + item availability push)
- Photo proof on task completion (object storage)
- Onboarding wizard for a new owner (create outlet, upload menu CSV)

### P1
- POS: KOT print, split bill, table map view, running/parked bills
- KDS: multi-station routing (tandoor / hot / cold / griddle), expo screen, bump timing SLA
- Inventory: batch/expiry, store transfers, wastage/variance vs recipes
- Procurement: PR → RFQ → PO flow, WhatsApp vendor acceptance, invoice matching
- CRM: campaign engine, WhatsApp broadcast, review QR
- Multi-outlet governance (company → brand → outlet)

### P2
- Central kitchen production planning
- Hotel PMS integration
- Franchise controls + advanced approvals
- Offline-first sync
- Owner insights via LLM narratives ("Your food cost is up 3% because...")

## v1.2 additions (2026-02-07)
- ✅ **Onboarding wizard** — 4-step: outlet name → menu CSV import (with sample download) → staff invite → done. Owner/manager can self-serve. Route: `/onboarding`
- ✅ **Object storage (Emergent)** — `POST /api/uploads` for camera photos. Token-guarded serve at `/api/files/{id}?auth=TOKEN`. Task photo attach via `PATCH /api/tasks/{id}/photo`. Camera capture wired into Task Feed cards.
- ✅ **Aggregator webhooks** — `POST /api/webhooks/swiggy` and `/webhooks/zomato` (public, HMAC-ready). Auto-create orders visible in KDS with source badge. Settings page toggle to mark outlet online/offline per aggregator.
- ✅ **WhatsApp vendor acceptance** — `GET /api/purchase-orders/{id}/whatsapp-link` returns pre-populated `wa.me` link with PO details + one-tap `/vendor/accept/{id}?token=...` accept URL. Vendor lands on branded acceptance page. **No API keys required** — proven Indian SMB pattern.
- ✅ **KDS station routing** — station tabs (all/tandoor/hot/griddle/cold/beverage) filter tickets. Source badge on aggregator tickets.
- ✅ **POS enhancements** — Print KOT button opens print-formatted HTML in new window with station-grouped items.
- ✅ Settings page with webhook URLs shown for aggregator account manager handoff.

Test evidence: `/app/test_reports/iteration_3.json` — 17/17 backend pass, all frontend flows verified.

## v1.3 additions (2026-02-07)
- ✅ **Multi-outlet governance** — Company → Brand → Outlet (`/organization`). Seeded 1 company (FeastCloud Foods), 2 brands, 3 outlets (Bengaluru/Delhi/Hyderabad). Cross-outlet performance table with revenue/orders/AOV per outlet + totals.
- ✅ **Production runs + Wastage** (`/production`) — Log a recipe run: auto-consumes ingredients per recipe formula × yield multiplier, records theoretical vs actual cost, computes variance. Separate wastage log with reason enum. Variance summary stat row on top.
- ✅ **Inventory batch/expiry** — Every inventory item now has a Batches dialog (Layers icon). Add batch with qty + expiry date + cost/unit; stock auto-increments. `/api/inventory/expiring?days=7` powers "N expiring" alert.
- ✅ **AI daily brief on Dashboard** — Sparkles card with Generate/Refresh button → GET `/api/dashboard/insights` calls Claude Sonnet 4.6 with real metrics context (revenue, wastage, variance, low-stock) and returns actionable markdown narrative.
- ✅ **HMAC signature enforcement + DLQ** — Swiggy/Zomato webhooks now REQUIRE valid `X-{Aggregator}-Signature` (HMAC-SHA256 with `{SWIGGY|ZOMATO}_WEBHOOK_SECRET`). Unsigned/invalid requests return 401 AND get pushed to DLQ. Owner sees DLQ card on Dashboard with Redrive button per entry.

Test evidence: `/app/test_reports/iteration_4.json` — 17/17 backend, 100% frontend flows.

## Known tech-debt for next iteration
- server.py has grown to 1659 lines — split into `routers/` (webhooks, dlq, org, production, inventory_batches, insights).
- `_create_aggregator_order` uses `count_documents` for ticket_no — race under concurrency. Move to `$inc` counter.
- `/production` doesn't wrap multi-inventory updates in a transaction.
- `/dashboard/insights` has no cache — owner refreshes will burn tokens. Add 30-60s TTL cache.
- Cross-outlet report uses fixed 48/34/18 split until orders/inventory carry `outlet_id`.
- Native `<select>` in a few dialogs — replace with shadcn Select for consistency.
