# Restaurant OS - Staff-First AI Multilingual

## Original Problem Statement
Build a Staff-First AI Multilingual Restaurant Operating System for the Indian food service market — not just a POS, but a full OS where every staff member knows the next task in their own language, with AI turning voice into clean operational data.

## Core Value Proposition
"Every staff member knows the next task, in their own language, with AI turning voice, photos and routine actions into clean operational data."

## User Personas (Roles)
- **Owner / Manager** — cross-outlet dashboards, task oversight
- **Chef** — station-focused KDS, recipes with multilingual SOP
- **Cashier / Server** — low-click POS with large buttons
- **Cleaner / Helper / Storekeeper** — icon-led task feeds, voice input

## Implemented (v1.0 — 2026-02-07)
- ✅ **Auth**: JWT with 7 seeded role-based demo accounts (password: `demo1234`)
- ✅ **Role-based Task Feed**: 13 seeded tasks; role-filtered; priority sorting; start/complete flow
- ✅ **Multilingual UI**: English + Hindi + Tamil (task titles, menu items, UI strings)
- ✅ **POS**: 8 menu items with categories, cart, ticket creation with computed totals
- ✅ **KDS (dark mode)**: Live tickets, elapsed timer, overdue indicator, status advancement (new→preparing→ready)
- ✅ **Inventory**: 8 items with reorder-level alerts, +/- stock adjustment, low-stock badge
- ✅ **Recipes**: Multilingual SOP cards with steps, ingredients, station
- ✅ **Attendance**: Check-in/out with computed hours
- ✅ **Owner Dashboard**: Revenue, orders, tasks, low-stock alerts, 7-day trend chart, orders by status
- ✅ **AI Voice FAB** (universal): MediaRecorder → Whisper STT → Claude Sonnet 4.6 → structured JSON action (GRN, wastage, task, note); save as task
- ✅ **Design**: Terracotta+Marigold palette, Outfit/Manrope/JetBrains Mono fonts, tactile large touch targets

## Tech Stack
- Backend: FastAPI + MongoDB (motor), JWT, bcrypt
- Frontend: React 19, Tailwind, shadcn/ui, Recharts, Sonner
- AI: emergentintegrations — `whisper-1` (STT) + `anthropic/claude-sonnet-4-6` (parse)
- Universal Key: `EMERGENT_LLM_KEY`

## Backlog (Prioritized)
### P0 remaining
- Add barcode/QR scanner UI for storekeeper GRN
- Photo proof upload on task completion (object storage)

### P1
- Procurement engine (PR → RFQ → PO → GRN → invoice)
- Vendor portal / WhatsApp acceptance
- Central kitchen production planning
- Payroll export (CSV / spreadsheet formats)
- CRM: guest feedback + loyalty

### P2
- Advanced AI auto-actions (auto-draft POs from depletion)
- Multi-outlet hierarchy management
- Hotel PMS integration (banquet/room service)
- Franchise controls + advanced approvals
- Offline-first sync with local queues
- Ads attribution + spend orchestration

## Credentials
See `/app/memory/test_credentials.md`
