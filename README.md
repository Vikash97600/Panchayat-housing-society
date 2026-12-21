[![License](https://img.shields.io/github/license/Vikash97600/Panchayat-society-app)](LICENSE)

# 🏘️ Panchayat — Housing Society Management System

> A comprehensive, production-level web-based Housing Society Management System built for Indian residential societies. Replaces WhatsApp groups, paper registers, and manual processes with an AI-powered, real-time platform.

![Django](https://img.shields.io/badge/Django-4.2-092E20?style=flat&logo=django&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat&logo=python&logoColor=white)
![Bootstrap](https://img.shields.io/badge/Bootstrap-5-7952B3?style=flat&logo=bootstrap&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-8.0-4479A1?style=flat&logo=mysql&logoColor=white)
![Channels](https://img.shields.io/badge/Django_Channels-4.x-green?style=flat&logo=django&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-1.5_Flash-4285F4?style=flat&logo=google&logoColor=white)

---

## 📋 Table of Contents

- [Overview](#-overview)
- [Features](#-features)
- [Tech Stack](#-tech-stack)
- [Project Demo Video](#-project-demo-video)
- [User Roles & Permissions](#-user-roles--permissions)
- [Installation](#-installation)
- [Quick Start Credentials](#-quick-start-credentials)
- [API Reference](#-api-reference)
- [Database Schema](#-database-schema)
- [Project Structure](#-project-structure)
- [Troubleshooting](#-troubleshooting)

---

## 🏠 Overview

**Panchayat** solves real everyday problems faced by housing societies:

| Problem | Solution |
|---|---|
| 420 unread WhatsApp messages | Centralized complaint ticketing with voice & photo support |
| Leaky tap voice notes going untracked | AI reads complaints and gives a 3-point summary |
| No idea where maintenance money goes | Transparent maintenance ledger with AI explanation |
| Parking disputes at 11 PM | Structured complaint system with priority flags |
| Dusty rule books nobody reads | Bylaw bot — ask "Can I renovate on Sunday?" instantly |
| Domestic staff entering unverified | Visitor Management with live photo capture |
| Emergency with no fast response | One-tap Emergency Alert System with real-time WebSocket push |

**Target Audience:** Societies with 50 to 500+ flats managed by housing society committees in India.

---

## ✨ Features

### 🎫 Complaint Management
- Submit text or **voice complaints** (Hindi, Marathi, English, Tamil supported)
- **Proof of Complaint** — residents can capture a live photo as evidence using their webcam and submit it with the complaint
- AI-powered **Inbox Summary** using Google Gemini — groups similar complaints, flags urgent ones
- Status timeline: `Open → In Progress → Resolved → Closed`
- Committee can assign, update status, add internal notes, and view proof images

### 🤖 Bylaw Bot (AI)
- Upload society bylaw PDF → text auto-extracted
- Chat-style interface to ask any bylaw question
- Gemini answers with exact Rule numbers cited
- Quick-question chips: *"Gym hours?", "Can I renovate on Sunday?", "Visitor parking rule?"*

### 🔧 Service Booking
- Book Plumber, Electrician, Laundry, Carpenter
- Interactive calendar date picker + available time slots
- Cancel up to 2 hours before the slot

### 💰 Maintenance & Finance
- Monthly expense ledger (salaries, AMC, fuel, water, sinking fund, etc.)
- Per-flat dues auto-calculated: `per_flat = total_maintenance / total_flats`
- AI generates plain-language explanation of the monthly breakdown
- Committee marks dues as paid with payment reference
- PDF invoice generation with email delivery

### 📢 Notice Board
- Pin important notices (always shown at top)
- Expiry date support
- Visible to all roles

### 🛡️ Admin Panel
- Society and user management
- Approve/reject registrations
- Bylaw PDF version history
- Vendor and slot management
- **Immutable audit logs** — every action logged (who, what, when)

### 💬 Real-Time Chat
- Direct messaging between **Committee members** and **Residents** via WebSockets
- Chat history preserved for future reference
- Real-time message delivery with visual indicators

### 🚨 Emergency Alert System *(Real-Time)*
- **One-tap emergency trigger** for Fire 🔥, Medical 🚑, and Theft 🚨
- Instantly broadcasts to Security Guards, Committee Members, and Residents via **Django Channels WebSockets**
- **Strict multi-society isolation** — alerts never cross society boundaries
- **Priority-ordered active alerts panel** (Fire > Medical > Theft)
- **60-second cooldown** anti-spam protection per resident
- **10-second cancellation window** after triggering
- Programmatic **Web Audio API sirens** — no static audio files needed
- **Fullscreen Fire Emergency Modal** on Committee dashboard with blinking red animation
- **Visitor entry lockout** during active emergencies (checkout remains functional)
- Guards and committee members can resolve alerts

### 👮 Security Guard Dashboard
- Dedicated dashboard at `/security-panel/`
- Managed by committee members (Secretary/Treasurer only)
- **Premium profile card** with glassmorphism styling and self-service password reset
- Tabs: New Entry, Verify Passcode, Pending Approvals, Currently Inside, Logs

### 📷 Visitor Management with Photo Capture
- **Live webcam photo capture** of visitors during gate registration
- Base64-encoded photo stored per visitor log
- Circular avatar thumbnails in all log views (Inside, Pending, History)
- Photo preview modal on click — available to Guards, Committee, and Residents
- Ad-hoc visitor registration → resident approval flow with live photo in approval notification
- Resident Pre-Approval with 6-digit passcode (valid for the day)
- Multi-society isolated logs with CSV export and pruning (30-day delete)

### 🏢 Society Setup Workflow
- Society created with `is_active: False` initially
- Admin assigns Secretary & Treasurer → Society auto-activates
- Only Secretary can add residents (no public registration)
- Controlled onboarding ensures proper governance

---

## 🛠️ Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| Frontend | HTML5, CSS3, JavaScript, Bootstrap 5 | Responsive UI with purple brand theme |
| Backend | Python 3.11, Django 4.2 | Robust web framework |
| REST API | Django REST Framework + JWT Auth | Token-based API authentication |
| Real-Time | Django Channels 4.x + WebSockets | Emergency alerts, live chat |
| Channel Layer | In-Memory (Dev) / Redis (Prod) | WebSocket group messaging |
| Database | MySQL 8 | Relational data storage |
| AI — Text | Google Gemini 1.5 Flash | Bylaw Q&A and complaint summaries |
| AI — Voice | Groq Whisper Large V3 | Voice complaint transcription |
| Audio | Web Audio API | Programmatic emergency sirens |
| File Storage | Django FileField | Local storage (S3-ready) |

---

## ▶️ Project Demo Video

Watch demo video : https://drive.google.com/file/d/1irFdEUDbPq7_2arh4Gy8kUIPc8DNAiRV/view?usp=sharing

---

## 👥 User Roles & Permissions

Four roles: **Admin**, **Committee**, **Resident**, **Guard**

| Feature | Admin | Committee | Resident | Guard |
|---|:---:|:---:|:---:|:---:|
| Login to system | ✅ | ✅ | ✅ | ✅ |
| Submit complaint | ❌ | ❌ | ✅ | ❌ |
| Attach proof photo to complaint | ❌ | ❌ | ✅ | ❌ |
| View complaint proof photo | ✅ | ✅ | Own only | ❌ |
| Resolve complaint | ❌ | ✅ | ❌ | ❌ |
| Ask bylaw bot | ✅ | ✅ | ✅ | ❌ |
| Book services | ❌ | ❌ | ✅ | ❌ |
| Enter maintenance | ❌ | ✅ | ❌ | ❌ |
| Post notices | ✅ | ✅ | ❌ | ❌ |
| Trigger emergency alert | ❌ | ❌ | ✅ | ❌ |
| Resolve emergency alert | ❌ | ✅ | ❌ | ✅ |
| Pre-approve guests | ❌ | ❌ | ✅ | ❌ |
| Register gate entry (with photo) | ❌ | ❌ | ❌ | ✅ |
| Verify passcode | ❌ | ❌ | ❌ | ✅ |
| Approve ad-hoc visitor | ❌ | ❌ | Own only | ❌ |
| Visitor exit checkout | ❌ | ❌ | ❌ | ✅ |
| Manage guard accounts | ✅ | ✅ | ❌ | ❌ |
| Prune/export visitor logs | ❌ | ✅ | ❌ | ✅ |
| View audit logs | ✅ | ✅ | ❌ | ❌ |
| Approve users | ✅ | ✅ | ❌ | ❌ |

**Access URLs:**
- Admin → `/admin-panel/`
- Committee → `/committee/`
- Resident → `/resident/`
- Guard → `/security-panel/`

---

## ⚙️ Installation

### Prerequisites

- [Python 3.11+](https://www.python.org/downloads)
- [MySQL 8.0+](https://dev.mysql.com/downloads/mysql)
- [Git](https://git-scm.com) (optional)

### Step 1 — Clone the Repository

```bash
git clone https://github.com/Vikash97600/Panchayat-society-app.git
cd Panchayat-society-app
```

### Step 2 — Create Virtual Environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Mac/Linux
source venv/bin/activate
```

### Step 3 — Install Dependencies

```bash
pip install -r requirements.txt
```

> This project uses `PyMySQL` for Windows-compatible MySQL access — no C compiler required.

### Step 4 — Create MySQL Database

```sql
CREATE DATABASE panchayat_db 
  CHARACTER SET utf8mb4 
  COLLATE utf8mb4_unicode_ci;
```

### Step 5 — Create `.env` File

Create a `.env` file in the project root:

```env
SECRET_KEY=your-django-secret-key
DEBUG=True
DB_NAME=panchayat_db
DB_USER=root
DB_PASSWORD=root
DB_HOST=localhost
DB_PORT=3306
EMAIL_HOST=
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
DEFAULT_FROM_EMAIL=
GEMINI_API_KEY=your-gemini-api-key
GROQ_API_KEY=your-groq-api-key
```

> **Getting API Keys:**
> - **Gemini:** [aistudio.google.com](https://aistudio.google.com) → Sign in → Get API Key (free tier)
> - **Groq:** [console.groq.com](https://console.groq.com) → Sign up → API Keys (free tier)

### Password recovery and resident registration

Set the mail host, credentials and authorised sender in the private environment and restart Django. Use the port and encryption mode specified by your SMTP provider. For implicit TLS, set `EMAIL_USE_SSL=True` and `EMAIL_USE_TLS=False`. Never commit mail credentials. Without a host and sender, email recovery returns a service unavailable response.

Approved members can request a code under **Forgot password** and paste it into **I already have a code**. A code expires in one hour. Requesting another after the one-minute cooldown replaces it. Delivery failures are logged on the server without the code. The default recovery rate limits use a per-process cache.

Only active societies appear on the public registration form. Verify the applicant and their flat before approving them under **Admin → Users**. Approval creates the resident record. Existing sessions may require a fresh login when password-based JWT revocation is first enabled.

### Step 6 — Run Migrations

```bash
python manage.py migrate
```

### Step 7 — Seed Sample Data

```bash
python manage.py seed_panchayat
```

### Step 8 — Start the Server

```bash
python manage.py runserver
```

Open your browser at: **http://127.0.0.1:8000**

> **Note:** For real-time WebSocket features (Emergency Alerts, Chat), the Django Channels server must be running. `runserver` supports this out of the box in development mode.

---

## 🚀 Quick Start Credentials

After seeding, use these credentials to log in:

| Role | Email | Password |
|---|---|---|
| Admin | `admin@panchayat.com` | `Admin@123` |
| Committee (Secretary) | `secretary@splendour.com` | `Committee@123` |
| Committee (Treasurer) | `treasurer@splendour.com` | `Committee@123` |
| Resident | `resident1@panchayat.com` | `Resident@123` |
| Resident | `resident2@panchayat.com` | `Resident@123` |

### Page URLs

| Page | URL |
|---|---|
| Login | `/login/` |
| Register | `/register/` |
| Admin Panel | `/admin-panel/` |
| Committee Dashboard | `/committee/` |
| Resident Dashboard | `/resident/` |
| Security Guard Dashboard | `/security-panel/` |

> **Note:** New registrations require admin approval. Until approved, login returns *"Account not approved yet"*.

> **New Workflow:** After seeding, the society is inactive. Admin → Admin Panel → Assign Committee. Once Secretary & Treasurer are assigned, society activates and the Secretary can add residents.

---

## 📡 API Reference

All APIs use JWT authentication. Token is stored in `localStorage` after login.

### Authentication

| Endpoint | Method | Description |
|---|---|---|
| `/api/auth/register/` | `POST` | Register new resident |
| `/api/auth/login/` | `POST` | Login and get JWT tokens |
| `/api/auth/logout/` | `POST` | Logout (blacklist token) |
| `/api/auth/me/` | `GET` | Get current user profile |
| `/api/auth/users/` | `GET` | List all users (Admin/Committee) |
| `/api/auth/users/<id>/approve/` | `PUT` | Approve user registration |
| `/api/auth/assign-committee/` | `POST` | Assign Secretary & Treasurer (Admin) |
| `/api/auth/add-resident/` | `POST` | Add resident (Secretary only) |

### Complaints

| Endpoint | Method | Description |
|---|---|---|
| `/api/complaints/` | `GET` | List complaints |
| `/api/complaints/` | `POST` | Create complaint (supports `proof_image` Base64 field) |
| `/api/complaints/<id>/` | `GET` | Get complaint detail (includes `proof_image`) |
| `/api/complaints/<id>/` | `PUT` | Update complaint |
| `/api/complaints/<id>/` | `DELETE` | Delete complaint |
| `/api/complaints/<id>/notes/` | `POST` | Add note to complaint |
| `/api/complaints/voice/transcribe/` | `POST` | Transcribe voice complaint |

### 🚨 Emergency Alerts

| Endpoint | Method | Description |
|---|---|---|
| `/api/alerts/` | `POST` | Trigger an emergency alert (Fire/Medical/Theft). 60-second cooldown enforced. |
| `/api/alerts/` | `GET` | List all active alerts for the society |
| `/api/alerts/<id>/cancel/` | `POST` | Cancel alert within 10-second window (Resident only) |
| `/api/alerts/<id>/resolve/` | `POST` | Resolve alert (Guard/Committee only) |

**WebSocket Endpoint:**
```
ws://127.0.0.1:8000/ws/alerts/?token=<jwt_token>
```
Joins `society_<id>_alerts` group. Receives events: `triggered`, `cancelled`, `resolved`.

### Bylaws

| Endpoint | Method | Description |
|---|---|---|
| `/api/bylaws/` | `GET` | List bylaws |
| `/api/bylaws/upload/` | `POST` | Upload bylaw PDF |
| `/api/bylaw/ask/` | `POST` | Ask bylaw question |

### Services & Bookings

| Endpoint | Method | Description |
|---|---|---|
| `/api/services/` | `GET` | List services |
| `/api/services/<id>/slots/` | `GET` | Get available slots |
| `/api/bookings/` | `GET` | List bookings |
| `/api/bookings/` | `POST` | Create booking |
| `/api/bookings/<id>/cancel/` | `PUT` | Cancel booking |

### Finance

| Endpoint | Method | Description |
|---|---|---|
| `/api/finance/maintenance/` | `GET` | List maintenance entries |
| `/api/finance/maintenance/<month>/` | `GET` | Get month summary |
| `/api/finance/dues/` | `GET` | List all dues (Admin/Committee) |
| `/api/finance/dues/me/` | `GET` | Get my dues |
| `/api/finance/dues/<id>/mark-paid/` | `PUT` | Mark dues as paid |
| `/api/finance/invoices/<id>/download/` | `GET` | Download PDF invoice |

### Visitors & Guards

| Endpoint | Method | Description |
|---|---|---|
| `/api/visitors/` | `GET` | List visitor logs (filter by `name`, `date`, `month`) |
| `/api/visitors/` | `POST` | Create visitor entry (accepts optional Base64 `photo`) |
| `/api/visitors/<id>/approve/` | `POST` | Approve or deny ad-hoc visitor (Resident) |
| `/api/visitors/<id>/check-in/` | `POST` | Check-in approved visitor (Guard) |
| `/api/visitors/<id>/check-out/` | `POST` | Check-out visitor (Guard) |
| `/api/visitors/verify-passcode/` | `POST` | Verify 6-digit pre-approval passcode (Guard) |
| `/api/visitors/delete-old/` | `DELETE` | Delete logs older than 30 days |
| `/api/visitors/export/` | `GET` | Export logs for a `date` to CSV |
| `/api/visitors/guards/` | `GET` | List guards in society (Committee) |
| `/api/visitors/guards/` | `POST` | Add new guard (Committee) |
| `/api/visitors/guards/<id>/` | `GET/PUT/DELETE` | Manage individual guard (Committee) |

### Notices

| Endpoint | Method | Description |
|---|---|---|
| `/api/notices/` | `GET` | List notices |
| `/api/notices/` | `POST` | Create notice |
| `/api/notices/<id>/` | `DELETE` | Delete notice |

### AI

| Endpoint | Method | Description |
|---|---|---|
| `/api/ai/summary/` | `GET` | Get AI complaint summary |

### Chat

| Endpoint | Method | Description |
|---|---|---|
| `/api/chat/rooms/` | `GET` | List chat rooms |
| `/api/chat/rooms/` | `POST` | Create chat room |
| `/api/chat/rooms/<id>/messages/` | `GET` | Get messages in a room |
| `/api/chat/rooms/<id>/messages/` | `POST` | Send message to a room |

---

## 🗄️ Database Schema

### Key Tables

**`societies`** — `id`, `name`, `address`, `city`, `state`, `wing_count`, `total_flats`, `plan_type`, `is_active`, `created_at`

**`users` (CustomUser)** — `id`, `username`, `email`, `password`, `role` (admin/secretary/treasurer/committee/resident/guard), `flat_no`, `wing`, `phone`, `society_id`, `is_approved`, `is_active`, `created_at`

**`complaints`** — `id`, `society_id`, `submitted_by_id`, `title`, `description`, `audio_file_path`, `ai_transcript`, `language`, `category`, `priority` (low/medium/urgent), `status` (open/in_progress/resolved/closed), `assigned_to_id`, **`proof_image` (TEXT, Base64)**, `created_at`, `updated_at`

**`visitors`** — `id`, `society_id`, `name`, `phone`, `wing`, `flat_no`, `purpose`, `status` (pending/approved/denied/entered/exited), `resident_id`, `created_by_id`, `entry_time`, `exit_time`, `passcode`, `is_pre_approved`, **`photo` (TEXT, Base64)**, `created_at`, `updated_at`

**`emergency_alerts`** — `id`, `society_id`, `triggered_by_id`, `alert_type` (fire/medical/theft/other), `priority` (1=Fire, 2=Medical, 3=Theft), `location`, `status` (active/resolved/cancelled), `resolved_by_id`, `triggered_at`, `resolved_at`

Other tables: `bylaws`, `services`, `service_slots`, `bookings`, `maintenance_categories`, `maintenance_ledger`, `dues`, `notices`, `audit_logs`, `complaint_notes`, `chat_rooms`, `chat_messages`

---

## 📁 Project Structure

```
Panchayat-housing-society-main/
├── .env                          ← Secret keys (never commit)
├── manage.py
├── requirements.txt
├── panchayat/
│   ├── settings.py               ← Django + Channels config
│   ├── urls.py                   ← Master URL routing
│   ├── asgi.py                   ← ASGI entry (Channels + JWT auth middleware)
│   └── wsgi.py
├── apps/
│   ├── accounts/                 ← Auth, users, societies
│   ├── complaints/               ← Complaint management + voice + proof image
│   ├── bylaws/                   ← PDF upload + AI Q&A
│   ├── services/                 ← Service booking
│   ├── finance/                  ← Maintenance + dues + PDF invoices
│   ├── notices/                  ← Notice board
│   ├── chat/                     ← Real-time messaging (WebSocket)
│   ├── visitors/                 ← Visitor management + guard accounts
│   │   ├── models.py             ← Visitor (with photo), guard management
│   │   ├── views.py              ← Entry, approval, check-in/out, export
│   │   └── urls.py
│   ├── alerts/                   ← 🚨 Emergency Alert System (NEW)
│   │   ├── models.py             ← EmergencyAlert model
│   │   ├── views.py              ← Trigger, cancel, resolve APIs
│   │   ├── consumers.py          ← AlertConsumer WebSocket handler
│   │   ├── routing.py            ← WebSocket URL routing
│   │   ├── serializers.py        ← Alert serializers with cooldown validation
│   │   └── tests.py              ← 9 alert + 3 WebSocket auth tests
│   └── ai_engine/                ← Gemini + Groq integrations
│       ├── gemini_client.py
│       ├── groq_client.py
│       └── views.py
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── register.html
│   ├── admin.html                ← Admin panel
│   ├── committee.html            ← Committee dashboard (emergency modal, visitor logs)
│   ├── resident.html             ← Resident dashboard (emergency buttons, proof capture)
│   └── security_panel.html       ← Guard dashboard (photo capture, emergency panel)
├── static/
│   ├── css/
│   │   ├── panchayat.css         ← Core styles
│   │   └── themes.css            ← Theme system (6 themes)
│   └── js/
│       ├── api.js                ← Fetch with JWT
│       ├── voice-recorder.js
│       ├── admin.js
│       ├── committee.js          ← Emergency alerts, visitor logs, fire modal
│       ├── resident.js           ← Emergency trigger, proof photo, visitor approval
│       └── security.js           ← Guard operations, photo capture
└── media/
    ├── bylaws/                   ← Uploaded PDFs
    └── audio/                    ← Voice recordings
```

---

## 🔧 Troubleshooting

### `mysqlclient` not found
```bash
pip install -r requirements.txt  # uses PyMySQL, no compilation needed
```

### `Unknown database 'panchayat_db'`
Create the database in MySQL first (see Step 4 in Installation).

### Invalid credentials on login
Re-run the seed command:
```bash
python manage.py seed_panchayat
```

### Redirected to login on every page
Token expired. Log in again. Check via DevTools → `F12` → Application → Local Storage.

### Microphone or Camera permission denied
Click the lock icon in the browser URL bar → Allow Microphone / Allow Camera.
> Camera and microphone features only work on `localhost` or `HTTPS`.

### WebSocket connection fails (`ws://` error)
Ensure `DEBUG=True` in `.env`. Django Channels uses `InMemoryChannelLayer` in dev mode — no Redis required.

### Bylaw Bot says "Bylaws not found"
Admin must upload a bylaw PDF first: `/admin-panel/` → Bylaws → Upload PDF.

### Emergency alert not broadcasting in real time
- Confirm the server is running with `runserver` (Channels-compatible)
- Open DevTools → Console — check for WebSocket connection errors
- Ensure JWT token is valid and passed as `?token=<jwt>` in the WS URL

### Edit / Delete button not showing on complaint

| Button | Visible when status is |
|---|---|
| Edit | Open, In Progress |
| Delete | Open only |

---

## 🧪 Test Suite

All 34 tests pass across the full project:

```bash
python manage.py test
# Ran 34 tests in ~22s — OK
```

Covered modules:
- **Visitor Management** (7 tests) — isolation, pre-approval, ad-hoc flows
- **Complaints** (4 tests) — proof image submission, cross-society isolation
- **Finance** (6 tests) — invoices, dues
- **Services & Bookings** (5 tests)
- **Emergency Alerts** (9 tests) — trigger, cooldown, cancel, resolve, lockout, isolation
- **WebSocket Auth** (3 tests) — valid token, invalid token, no token

---

## 📄 License

This project is for educational/demo purposes. Built for Mahindra Splendour CHS.

---

*Built with Django 4.2 · Django Channels · Bootstrap 5 · Google Gemini · Groq Whisper · Web Audio API*
