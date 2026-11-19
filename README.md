# Multi-Tenant Publishing Platform

A full-stack, multi-tenant blogging and publishing SaaS built with **Django 5.2 LTS**, **Django REST Framework**, **React (Vite + JavaScript)**, and **PostgreSQL Row-Level Security (RLS)**.

Users can create isolated **Publications (Tenants)**, collaborate with team members using role-based access control (`Owner`, `Editor`, `Author`), write rich-text articles with **Tiptap**, and publish SEO-friendly public blogs.

> **Status:** Active Development (16-Day Build)

---

## Key Architectural Highlights

* **Database-Enforced Multi-Tenancy (Postgres RLS):** Uses a shared PostgreSQL schema where every tenant-owned table carries a `tenant_id` protected by `FORCE ROW LEVEL SECURITY` policies and a restricted non-superuser database role (`app_user`).
* **Defense-in-Depth Isolation:** Combines DRF `Membership` permission checks, transaction-scoped `set_config('app.current_tenant_id', ...)`, custom Django ORM managers, and PostgreSQL RLS policies to prevent cross-tenant data leaks.
* **Role-Based Access Control (RBAC):**
  * **Owner:** Manage publication settings, theme customization, team members, and all content.
  * **Editor:** Edit, publish, schedule, and delete any post; manage categories and tags.
  * **Author:** Create and edit own drafts; upload media.
* **XSS-Safe Rich-Text Pipeline:** Stores Tiptap editor output as structured JSON alongside server-side sanitized HTML cleaned with **`nh3`** (Rust-based HTML sanitizer).
* **Decoupled SPA + Stateless Auth:** React SPA communicates with a headless DRF API using JWT authentication (`simplejwt`) with automatic token refresh interceptors and `X-Publication-Slug` workspace scoping.

---

## Tech Stack

* **Backend:** Python, Django 5.2 LTS, Django REST Framework, `djangorestframework-simplejwt`, `nh3`
* **Frontend:** React (Vite, JavaScript), Tailwind CSS, TanStack Query, Axios, Tiptap
* **Database:** PostgreSQL 16 (Supabase) with Row-Level Security
* **Media & Hosting:** Cloudinary (Media), Render/Railway (Backend API), Vercel (Frontend SPA)

---

## Project Structure

```text
multi-tenant-publishing-platform/
├── backend/                # Django 5.2 + DRF Headless API
│   ├── config/             # Project settings, URLs, WSGI
│   ├── accounts/           # Custom User, JWT Auth, Membership RBAC
│   ├── tenants/            # Publication model, ORM managers, RLS SQL policies
│   └── content/            # Posts, Categories, Tags, nh3 HTML sanitization
├── frontend/               # React (Vite + JS) Creator Dashboard & Public Blog
└── .gitignore
```

---

## Local Setup

### 1. Backend Setup
```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env      # Add your Supabase DB URLs and Secret Key
python manage.py migrate --database=migrations
python manage.py runserver
```

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

---

## Security & Isolation Testing
Run the automated `pytest` suite to verify cross-tenant isolation, RBAC restrictions, and XSS sanitization:
```bash
cd backend
pytest
```
