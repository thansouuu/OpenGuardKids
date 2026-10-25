# 🎨 OpenGuard Kids – Frontend Web App (`React + Vite`)

> **Tech Stack:** React 18 · Vite · React Router (`react-router-dom`) · TailwindCSS · WebSocket  
> **Note:** Temporary multi-page React Frontend and Dual Child-PC WebSocket Simulator built for local end-to-end testing with `OGK-Server`.

---

## 🚀 How to Run Frontend Server

> **Prerequisite:** Make sure the **Backend Server (`http://127.0.0.1:8000`)** is running in a separate terminal before starting the Frontend.  
> *(On Windows PowerShell, use `npm.cmd` instead of `npm` if `.ps1` script execution is restricted).*

Mở **PowerShell / Terminal** và chạy:

```powershell
cd OpenGuardKids/frontend
npm.cmd install
npm.cmd run dev
```

- **Frontend Dev Server URL:** `http://127.0.0.1:5173` *(hoặc `http://localhost:5173`)*
- **Production Build:** `npm.cmd run build`

---

## 📂 Frontend Directory Structure

```text
frontend/
├── index.html                        # Root HTML template with TailwindCSS
├── package.json                      # Dependencies (react, react-dom, react-router-dom, vite)
├── vite.config.js                    # Vite Dev Server config (port 5173) & API/WebSocket Proxy (/api, /ws)
└── src/
    ├── main.jsx                      # React DOM entry point
    ├── App.jsx                       # React Router setup, ProtectedRoute wrapper & MainLayout
    ├── context/
    │   └── AppContext.jsx            # Global State Management (Auth Token, CSRF Token, Child Profiles)
    ├── components/
    │   ├── Navbar.jsx                # Top Navigation Bar, Child Profile Switcher & Logout
    │   └── AgentSimulatorWidget.jsx  # Dual Child-PC Live WebSocket Simulator (Machine #1 & Machine #2)
    └── pages/
        ├── LoginPage.jsx             # Parent Login & Child-View Read-Only Login
        ├── RegisterPage.jsx          # Parent Account Registration
        ├── DashboardPage.jsx         # Family Overview, Per-Device / All-Device Remote Commands & Request Inbox
        ├── PoliciesPage.jsx          # Screen-Time Quotas, Web Filter Categories & 7×48 Weekly Schedule Matrix
        ├── ReportsPage.jsx           # Daily/Weekly Activity Summary, Top 10 Apps/Domains & Data Wipe
        ├── EnrollPage.jsx            # 8-Character One-Time Enrollment Code Generator (10m TTL)
        └── ChildViewPage.jsx         # Child Transparency Portal & Parent Audit Log Viewer
```

---

## ✨ Implemented Pages & Features

### 1. Authentication (`/login` & `/register`)
- **Parent Login & Registration:** Allows parents to register a new account (password $\ge 10$ characters) or log in to receive a session token and `CSRF Token`.
- **Child-View Login:** Allows a child to enter their `Child ID` and read-only `Child-View Token` (`cv_...`) directly on `/login` to access `/child-view` without a password.

### 2. Family Overview & Remote Commands (`/dashboard`)
- **Multi-Child Profile Switcher:** Switch between children in the header or create new child profiles (`+ Thêm con`).
- **Real-Time WebSocket Remote Control:**
  - Broadcast urgent commands to **all connected PCs** of the selected child (`LOCK_NOW`, `UNLOCK`, `ADD_TIME`).
  - Target **individual PCs** (`🔒 Khóa máy này`, `🔓 Mở máy này`, `+15 phút`) in the connected devices list.
- **Child Request Inbox:** View and **Approve / Reject** pending `TIME_EXTENSION` and `UNBLOCK_DOMAIN` requests from the child.

### 3. Policy Configuration & $7 \times 48$ Schedule Matrix (`/policies`)
- One-click **Age Group Presets** (`6–11` and `12–15`).
- Configurable **Weekday / Weekend Quotas** and **Curfew Hours**.
- Toggles for the 6 **Web Filter Categories** and **SafeSearch Enforcement**.
- Interactive **$7 \times 48$ Weekly Schedule Grid** (click any 30-minute slot to toggle Allow 🟩 / Block 🟥).

### 4. Activity Reports & Right to Erasure (`/reports`)
- Switch between **Daily (`day`)** and **Weekly (`week`)** aggregation views.
- Displays total usage duration, blocked attempt counts, **Top 10 Applications (`.exe`)**, and **Top 10 Second-Level Domains**.
- Includes the **🗑️ Delete All Child Data** button (`DELETE /api/v1/children/{child_id}/data`) to wipe server records and trigger `WIPE_LOCAL_CACHE` on the Agent.

### 5. Device Enrollment (`/enroll`) & Dual Child-PC Simulator (`AgentSimulatorWidget`)
- Generates **8-character One-Time Enrollment Codes** on `/enroll` after parental consent confirmation.
- Provides **2 independent simulated Child PCs (`Máy của con #1` and `Máy của con #2`)** in the right-hand panel:
  - Pair each simulated PC with its own 8-character code.
  - Maintain independent live **WebSocket connections** (`/ws/device/{device_id}`) to test per-device and broadcast commands in real time.
  - Send sample **Heartbeats**, **Batch Events**, and **Unlock Requests** from either machine.

### 6. Child Transparency Portal (`/child-view`)
- Uses `X-Child-View-Token` (read-only `child-view` role) to display the child's daily usage summary and the **Parent Rule-Change Audit Log (`audit_logs`)**.
