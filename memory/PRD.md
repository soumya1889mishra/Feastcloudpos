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
