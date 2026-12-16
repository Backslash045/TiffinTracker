# 🍱 TiffinTrack — Automated Meal & Advance Balance Tracker

Track daily tiffin deliveries (**Veg** vs. **Non-Veg** vs. **Skipped**), meal slots (**Morning / Afternoon / Night**), remaining prepaid meal balance, and advance payment history—automated via **WhatsApp** with a live web dashboard.

🌐 **Live Web App:** https://tiffin-tracker-azure.vercel.app

---

## 🚀 Quick Start (For Users)

Follow these 3 steps to start tracking your tiffin:

### 1. Create Your Account
1. Open **https://tiffin-tracker-azure.vercel.app**
2. Click **Create Account** and enter:
   - Your **Name**
   - Your **WhatsApp Phone Number** *(include your country code without `+`, e.g. `9198XXXXXXXX`)*
   - A **Password**

### 2. Link & Set Up Your WhatsApp Chat
1. Send **`hi`** to the TiffinTrack WhatsApp bot.
2. When prompted, reply with the **password** you created on the website (this keeps your account secure).
3. Answer the quick setup questions:
   - How many meals/day you get (`1`, `2`, or `3`) and which slots (`Morning`, `Afternoon`, `Night`)
   - What time you want daily reminders for each slot (e.g., `10:30 PM`)
   - Your monthly payment due day (`1`–`31`, or `skip`)
   - Any meals already taken in your current cycle (Veg / Non-Veg / Advance total)

### 3. Daily WhatsApp Commands
| Command | What it does |
|---|---|
| `veg` / `nonveg` | Logs a meal for your active slot (auto-infers slot if you have multiple) |
| `lunch nonveg` / `morning veg` | Logs a meal for a specific slot |
| `skip` | Marks a meal as skipped (`0` meals deducted) |
| `paid 3000 for 30 meals` | Logs an advance payment and credits meals |
| `status` | Shows remaining meals, cycle Veg/Non-Veg/Skipped counts & next due date |
| `undo` | Reverts your last logged entry |
| `setup` | Reconfigures meals/day, reminder times, or payment date |
| `lock` | Locks your WhatsApp chat (requires password again to unlock) |
| `help` | Lists all commands |

> **Daily Reminders:** At your chosen time(s), TiffinTrack sends a reminder with **`[Veg]`**, **`[Non-Veg]`**, and **`[Skip]`** tap buttons. If a reminder goes unanswered for **24 hours**, it is automatically marked as **Skipped**.

---

## ✨ Features
- **Multi-User Profiles & Auth:** Isolated balances, logs, and settings per phone number + password.
- **Dashboard Overview:** Remaining meals card (with low-balance warning & estimated days left), Veg / Non-Veg / Skipped counters (**Current Cycle** vs. **All-Time**), and Advance & Billing due tracker.
- **Interactive Log Feed:** Filter, quick-add, edit, or delete entries anytime from the web UI (with Dark/Light mode).
- **24/7 Cloud Architecture:** React + Vite + FastAPI on **Vercel**, **Neon PostgreSQL**, and **GitHub Actions** 15-minute reminder scheduler.

---

## 📁 Project Structure

```text
TiffinTrack/
├── .env.example
├── .github/workflows/
│   └── reminders.yml          # Free 15-min 24/7 reminder cron
├── api/
│   └── index.py               # Vercel Python serverless entrypoint
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── routers/           # auth, dashboard, logs, webhook, cron
│   │   └── services/          # auth_service, dashboard_service, reminder_service, whatsapp_*
│   └── tests/
│       └── test_api.py
├── frontend/
│   ├── package.json
│   └── src/
│       ├── App.tsx
│       ├── api.ts
│       ├── types.ts
│       └── components/        # AuthScreen, OverviewCards, QuickAddBar, LogsTable, Modals
├── requirements.txt           # Production Python deps for Vercel
└── vercel.json
```

---

## 🛠️ Self-Hosting & Local Development

### Local Run
```powershell
# 1. Backend (FastAPI)
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000

# 2. Frontend (React + Vite)
cd frontend
npm run dev
```
Open `http://localhost:5173`. You can test WhatsApp commands locally using the **WhatsApp Sim** button in the top-right of the dashboard.

### Cloud Deployment (Vercel Free + Neon PostgreSQL Free)
1. **Create a free PostgreSQL database** on [Neon](https://neon.tech) and copy the connection string (`postgresql://...`).
2. **Import the repo in [Vercel](https://vercel.com)** (select **Application Preset: `Other`** so `vercel.json` is used).
3. **Add Environment Variables** in Vercel (**Settings → Environment Variables**):
   - `DATABASE_URL` — your Neon PostgreSQL connection string
   - `JWT_SECRET` — a long random string for signing login tokens
   - `VERIFY_TOKEN` — webhook verification token (e.g., `tiffintrack_verify_token`)
   - `WHATSAPP_TOKEN` — Meta WhatsApp Cloud API permanent token
   - `PHONE_NUMBER_ID` — Meta WhatsApp Phone Number ID
   - `APP_URL` — your deployed URL (e.g., `https://tiffin-tracker-azure.vercel.app`)
   - `CRON_SECRET` — *(optional)* bearer secret matched with GitHub Actions secrets
4. **Connect Meta Webhook:**
   - **Callback URL:** `https://<your-vercel-domain>/webhook/whatsapp`
   - **Verify Token:** same as `VERIFY_TOKEN`
   - Subscribe to the **`messages`** webhook field.
