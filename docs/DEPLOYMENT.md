# SmokeTrace AI — Production Deployment Guide (Vercel + Supabase)

## 1. Database: Supabase Postgres
1. Create a new project at [supabase.com](https://supabase.com/).
2. Go to **Project Settings → Database → Connection string (URI)** (Transaction/Session pooler or Direct URI).
3. Copy the connection string:
   ```text
   postgresql://postgres.[project-ref]:[YOUR-PASSWORD]@aws-0-[region].pooler.supabase.com:6543/postgres?sslmode=require
   ```
4. SQLAlchemy (`backend/app/db/database.py`) automatically creates all tables (`synthetic_sensors`, `incidents`, `pipeline_logs`, etc.) on backend startup (`init_db()`).

---

## 2. Backend: FastAPI Service (Render / Railway / Fly.io)
Deploy the `backend/` directory as a Python web service using [backend/render.yaml](file:///c:/Users/samsung/Downloads/gat%20hack/backend/render.yaml) or [backend/Procfile](file:///c:/Users/samsung/Downloads/gat%20hack/backend/Procfile):
- **Root Directory:** `backend`
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Environment Variables:**
  - `DATABASE_URL` = your Supabase Postgres URI
  - `NASA_FIRMS_MAP_KEY` = your NASA FIRMS key
  - `OPENAQ_API_KEY` = your OpenAQ v3 key
  - `USE_MOCK_DATA` = `false`

---

## 3. Frontend: Vercel
1. Import the repository in [vercel.com](https://vercel.com/).
2. Set **Root Directory** to `frontend`.
3. Vercel auto-detects Vite (`npm run build`, output `dist`), and [frontend/vercel.json](file:///c:/Users/samsung/Downloads/gat%20hack/frontend/vercel.json) handles React Router SPA rewrites.
4. Set **Environment Variables** in Vercel:
   - `VITE_API_BASE_URL` = `https://<your-backend-domain>/api`
   - `VITE_CARTO_API_KEY` = (optional) your CARTO Basemaps key
5. Deploy.
