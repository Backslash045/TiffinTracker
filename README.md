# TiffinTrack — Automated Meal & Advance Balance Tracker

A personal web application to track daily tiffin deliveries (Veg vs. Non-Veg), meal slots, remaining prepaid meal balance, and advance payment history—automated via a Meta WhatsApp Cloud API webhook.

Default package: **Night Only Tiffin** (`Night` slot, 1 meal/day), configurable anytime in the **Package Settings** modal.

## Project Structure

```text
TiffinTrack/
├── .env.example
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── routers/
│   │   │   ├── dashboard.py
│   │   │   ├── logs.py
│   │   │   └── webhook.py
│   │   └── services/
│   │       ├── dashboard_service.py
│   │       ├── whatsapp_client.py
│   │       └── whatsapp_parser.py
│   └── tests/
│       └── test_api.py
└── frontend/
    ├── package.json
    └── src/
        ├── App.tsx
        ├── api.ts
        ├── types.ts
        └── components/
            ├── OverviewCards.tsx
            ├── QuickAddBar.tsx
            ├── LogsTable.tsx
            ├── PackageSettingsModal.tsx
            └── WhatsAppSimulatorModal.tsx
```

## Local Setup & Run

### 1. Backend (FastAPI + SQLite)
```powershell
cd D:\Antigravity\Projects\TiffinTrack\backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 2. Frontend (React + Vite)
```powershell
cd D:\Antigravity\Projects\TiffinTrack\frontend
npm run dev
```
Open `http://localhost:5173`.

## Testing the Webhook Locally (Mock Payloads)
You can use the **WhatsApp Sim** button in the top-right of the UI, or send a Meta-formatted payload directly to `http://localhost:8000/webhook/whatsapp`:

```powershell
$body = @{
  object = "whatsapp_business_account"
  entry = @(@{
    changes = @(@{
      value = @{
        messages = @(@{
          from = "919999999999"
          type = "text"
          text = @{ body = "nonveg" }
        })
      }
    })
  })
} | ConvertTo-Json -Depth 6

Invoke-RestMethod -Method Post -Uri "http://localhost:8000/webhook/whatsapp" -ContentType "application/json" -Body $body
```

Supported WhatsApp commands:
- `hi` / `setup` (interactive onboarding: asks how many meals/day you get & which slots)
- `veg` / `nonveg` (auto-selects slot from your package)
- `lunch nonveg` / `morning veg` (overrides slot explicitly)
- `paid 3000 for 30 meals` (logs an Advance Top-Up)
- `status` (replies with remaining balance & current cycle Veg/Non-Veg counts)
- `undo` (reverts the last logged entry)
- `help` (lists commands)

## Cloud Deployment (Vercel Free + Neon PostgreSQL Free)

1. **Create a free PostgreSQL database** on [Neon](https://neon.tech) (or via the Vercel Marketplace Neon integration) and copy the connection string (`postgresql://...`).
2. **Push `TiffinTrack` to GitHub** and import the repository in [Vercel](https://vercel.com).
   - Vercel automatically uses `vercel.json`, builds `frontend/dist`, and deploys `api/index.py` using the root `requirements.txt`.
3. **Add Environment Variables** in Vercel (`Project Settings -> Environment Variables`):
   - `DATABASE_URL` = your Neon PostgreSQL connection string
   - `VERIFY_TOKEN` = your chosen webhook verify token (e.g., `tiffintrack_verify_token`)
   - `WHATSAPP_TOKEN` = your Meta WhatsApp Cloud API token
   - `PHONE_NUMBER_ID` = your Meta Phone Number ID
   - `ALLOWED_PHONE_NUMBER` = *(optional)* your WhatsApp number with country code (e.g., `9198XXXXXXXX`)
4. **Connect Meta Webhook:**
   - Callback URL: `https://<your-vercel-domain>/webhook/whatsapp`
   - Verify Token: same as `VERIFY_TOKEN`
   - Subscribe to `messages`.

