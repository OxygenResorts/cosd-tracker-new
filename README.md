
COSD Coupon Tracker - Ready (Postgres-ready)
--------------------------------------------
This package is ready to upload to GitHub and deploy on Render (or similar) using a PostgreSQL database.

Included:
- app.py : FastAPI backend (uses DATABASE_URL env var). Falls back to SQLite only if DATABASE_URL not provided.
- requirements.txt
- static/: frontend files (login + dashboard)
- README with deployment steps

Default admin credentials:
  Username: admin
  Password: oxygen@123

Quick Deploy to Render:
1. Create a GitHub repo and push the contents of this folder (upload all extracted files, not the zip).
2. On Render, create a Web Service connected to your GitHub repo.
   - Build command: pip install -r requirements.txt
   - Start command: uvicorn app:app --host 0.0.0.0 --port 10000
3. Create a PostgreSQL instance on Render and copy the DATABASE_URL string.
4. In your Web Service settings -> Environment -> add DATABASE_URL with the Postgres URL.
5. Deploy the service. Visit the provided URL and login with admin / oxygen@123.
