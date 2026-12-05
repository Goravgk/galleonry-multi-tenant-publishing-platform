# Galleonry — Multi-Tenant Publishing Platform

**Your ideas. Your publication. Your editorial world.**

Galleonry is a full-stack, shared-schema multi-tenant publishing platform inspired by Ghost and Substack. Built with Django 5.2, PostgreSQL 16 Row-Level Security (RLS) and React, it lets writers and editorial teams create publications, collaborate through role-based permissions, customize themes and publish public blogs.

## Live Demo

| Resource | URL |
|---|---|
| Frontend | https://galleonry.vercel.app/ |
| Backend API | https://galleonry-api.onrender.com |
| All Publications | https://galleonry.vercel.app/publications |

### Demo Credentials

| Role | Email | Password |
|---|---|---|
| Owner | demo@example.com | DemoPass123! |
| Editor | editor@example.com | DemoPass123! |

> For demonstration purposes only.

## Screenshots

### Landing Page and Publications Directory (`/#publications`)
<img width="959" height="443" alt="image" src="https://github.com/user-attachments/assets/3699917d-5123-4d2b-8136-bd3a5ee0467e" /><img width="959" height="443" alt="image" src="https://github.com/user-attachments/assets/5487abf3-4f1b-4873-be75-7d0dd9759a93" />



### Dashboard (post list)
<img width="959" height="446" alt="image" src="https://github.com/user-attachments/assets/6a456edb-c507-4714-9799-2efbebf5d892" />


### Article Editor (Tiptap)
<img width="959" height="444" alt="image" src="https://github.com/user-attachments/assets/09649cf4-03b7-4238-b385-a9292616154c" />


### Theme Settings
<img width="959" height="446" alt="image" src="https://github.com/user-attachments/assets/3900aaf4-415d-4c2b-a28f-8e5de698d2e5" /><img width="959" height="446" alt="image" src="https://github.com/user-attachments/assets/3de6cf42-8909-44cd-9089-03b6c06bbfc7" /><img width="959" height="446" alt="image" src="https://github.com/user-attachments/assets/9fa76e98-17d0-4b53-882a-3eef6dc39cf4" /><img width="959" height="446" alt="image" src="https://github.com/user-attachments/assets/f0ab0e32-a6d9-4b5c-8e61-ad1238e215f6" />





### Public Blog Homepage (`/blog/field-notes`)
<img width="959" height="444" alt="image" src="https://github.com/user-attachments/assets/c844c3b5-83cf-4fb7-bd1f-503d8493b674" />
<img width="959" height="444" alt="image" src="https://github.com/user-attachments/assets/16686e7f-64ba-4135-8e20-7dbb47076f7c" />


### Public Article Page
<img width="959" height="446" alt="image" src="https://github.com/user-attachments/assets/c7ee4a7b-138d-4a17-b2c4-eff420b7301c" /><img width="959" height="445" alt="image" src="https://github.com/user-attachments/assets/07df19fa-5985-4b24-9049-1f5eb69fe0a5" />



## Features

- **Publishing:** multiple independent publications, a Tiptap editor storing JSON, server-side sanitized HTML (nh3), immediate or scheduled publishing, readable publication URLs.
- **Directory:** visitors discover publications without an account. `GET /api/public/publications/` returns up to 12 recently created publications, briefly cached with LocMemCache. Cards show name, logo, description, accent color, published article count and blog link.
- **Customization:** per-publication themes, accent colors, font pairings, CSS custom properties (`--pub-*`) and public layouts.
- **Collaboration:** role-based permissions through `can(user, publication, action)`.

| Role | Permissions |
|---|---|
| Owner | Manage settings, themes, team members and all content |
| Editor | Create, edit, publish, schedule and delete posts; manage categories and tags |
| Author | Create and edit own drafts; upload media |

## Security: Defense in Depth

```text
React SPA
   |  Authorization: Bearer <access_token>
   v
1. JWT authentication      -> identifies request.user
   |  X-Publication-Slug: <slug>
   v
2. Tenant resolution + RBAC -> Membership -> can(user, publication, action)
   |  transaction.atomic() + set_config
   v
3. PostgreSQL FORCE RLS     -> Post / Category / Tag / Media / Report
```

Tenant-owned queries run in an atomic transaction after setting the tenant context:

```sql
SELECT set_config('app.current_tenant_id', '<publication-uuid>', true);
```

The final `true` makes the setting transaction-local. RLS restricts rows to that tenant. It relies on the application setting the correct ID, so membership checks remain essential.

The `Publication` table has no restrictive RLS so visitors can discover publications. Public blog endpoints resolve the publication by slug, open a transaction, set the tenant context and then query its content.

## Technology Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, Django 5.2, Django REST Framework |
| Authentication | SimpleJWT |
| Database | PostgreSQL 16 (Supabase) |
| Frontend | React, Vite, JavaScript, Tailwind CSS |
| Editor and data | Tiptap, TanStack Query, Axios |
| Media and sanitization | Cloudinary, nh3 |
| Caching | Django LocMemCache |
| Hosting | Render / Railway, Vercel, Gunicorn |

## Local Development

**Prerequisites:** Python 3.12, Node.js and npm, PostgreSQL 16 or Supabase, `psql`, Git.

### 1. Clone

```bash
git clone YOUR_REPOSITORY_URL
cd galleonry
```

### 2. Database

From the repository root, run the initialization script with a privileged connection:

```bash
psql "postgresql://postgres:password@host:5432/postgres" -v ON_ERROR_STOP=1 -f docker/postgres-init.sql
```

| Role | Responsibility |
|---|---|
| `postgres` | Migrations and administration |
| `app_user` | Restricted runtime queries (no superuser, no `BYPASSRLS`) |

### 3. Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Create `backend/.env`:

```env
DEBUG=True
SECRET_KEY=your-development-secret
ALLOWED_HOSTS=localhost,127.0.0.1
DATABASE_URL=postgresql://app_user:password@host:5432/postgres
MIGRATION_DATABASE_URL=postgresql://postgres:password@host:5432/postgres
CORS_ALLOWED_ORIGINS=http://localhost:5173
CSRF_TRUSTED_ORIGINS=http://localhost:5173
# Add your Cloudinary variables here
```

```bash
python manage.py migrate --database=migrations
python manage.py seed_demo
python manage.py runserver
```

Backend: http://localhost:8000

### 4. Frontend

In a new terminal:

```bash
cd frontend
npm install
```

Create `frontend/.env`:

```env
VITE_API_BASE_URL=http://localhost:8000/api
```

```bash
npm run dev
```

Frontend: http://localhost:5173

## API Overview

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/register/` | Register |
| POST | `/api/auth/login/` | Log in |
| POST | `/api/auth/token/refresh/` | Refresh access token |
| GET | `/api/public/publications/` | Discover publications |
| GET | `/api/public/:slug/posts/` | List public posts |
| GET | `/api/public/:slug/posts/:postSlug/` | Retrieve an article |

Dashboard requests require:

```http
Authorization: Bearer <access_token>
X-Publication-Slug: systems-dispatch
```

## Demo Publications

`python manage.py seed_demo` is idempotent and creates **Systems Dispatch** (engineering), **Studio Notes** (design) and **Field Notes** (essays and culture), each with its own theme, categories, tags and three published articles.

## Testing

```bash
cd backend
pytest
```

Key scenarios: authentication and permissions, cross-tenant access prevention, RLS enforcement, transaction-local context, XSS sanitization, scheduled publishing, public endpoint isolation, cache invalidation and idempotent seeding. RLS tests must use the restricted runtime role.

## Deployment

### Backend (Render / Railway)

```env
DEBUG=False
SECRET_KEY=your-production-secret
ALLOWED_HOSTS=your-backend.onrender.com
DATABASE_URL=postgresql://app_user:password@your-supabase-host:5432/postgres
MIGRATION_DATABASE_URL=postgresql://postgres:password@your-supabase-host:5432/postgres
CORS_ALLOWED_ORIGINS=https://your-frontend.vercel.app
CSRF_TRUSTED_ORIGINS=https://your-frontend.vercel.app
# Add your Cloudinary variables here
```

Copy the exact host, port and username format from your Supabase dashboard. Use `CONN_MAX_AGE = 0` with pooled connections.

```bash
python manage.py migrate --database=migrations
python manage.py seed_demo   # optional demo data
gunicorn config.wsgi:application --workers 1 --threads 4 --bind 0.0.0.0:$PORT
```

### Frontend (Vercel)

```env
VITE_API_BASE_URL=https://your-backend.onrender.com/api
```

The SPA rewrite supports deep links such as `/blog/systems-dispatch`. Never put secrets in frontend variables.

## Engineering Decisions

- **Shared schema:** less infrastructure, with RLS enforcing tenant boundaries.
- **Lazy publishing:** posts are visible when `status == "published" and published_at <= timezone.now()`; no scheduler needed.
- **Caching:** keys use tenant ID, version and parameter hash. LocMemCache is per process, so invalidation isn't shared across instances.
- **Sanitization:** Tiptap JSON and HTML are stored separately; `Post.save()` sanitizes HTML with nh3.

## Out of Scope

Billing, Redis and Celery, reader accounts, likes and comments, custom domains.

## License

Released under the [MIT License](LICENSE).
