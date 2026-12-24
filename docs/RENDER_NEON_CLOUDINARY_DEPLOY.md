# Free Production Deployment: Render + Neon Postgres + Cloudinary

This guide deploys **Makeup & Mehendi Art** on a \$0 stack with:
- **Render** (Web Service running Gunicorn + WhiteNoise)
- **Neon** (Serverless PostgreSQL — persistent, no 30-day expiry)
- **Cloudinary** (Persistent cloud storage for uploaded images)

> **Important:** Make sure you deploy from the **`production-upgrade`** branch. Never commit `.env`, `db.sqlite3`, or SMTP/API secrets to Git.

---

## Step 1: Set Up Neon PostgreSQL (\$0)
1. Sign up at https://neon.tech and create a new project (e.g., `makeup-mehendi-art`).
2. Copy the **Connection String** (make sure it starts with `postgresql://` and ends with `?sslmode=require`).
3. Keep this handy — it will be your `DATABASE_URL` environment variable.

## Step 2: Set Up Cloudinary (\$0)
1. Sign up at https://cloudinary.com.
2. On the **Dashboard**, copy the **API Environment variable** (`CLOUDINARY_URL`), which looks like:
   ```
   cloudinary://<API_KEY>:<API_SECRET>@<CLOUD_NAME>
   ```
3. Keep this handy — it will be your `CLOUDINARY_URL` environment variable.

## Step 3: Push `production-upgrade` to GitHub
From `e:\Zindgi\ProjectOne\Demo\MyDemo`:
```powershell
git push -u origin production-upgrade
```
*(Your `main` branch stays completely untouched.)*

## Step 4: Deploy on Render (\$0)
1. Sign up at https://render.com and connect your GitHub repository (`Jaydeep-Patidar/Makeup-Mehendi-Art`).
2. Click **New + → Blueprint** and select the repo + **`production-upgrade`** branch (it detects `render.yaml` automatically).
   - *Note:* If your GitHub repo root is `Demo/MyDemo`, set **Root Directory** to the folder containing `manage.py`.
3. Render will prompt you for the secret environment variables (`sync: false`):
   | Key | Value |
   |---|---|
   | `DATABASE_URL` | Your Neon `postgresql://...?sslmode=require` connection string |
   | `CLOUDINARY_URL` | Your Cloudinary `cloudinary://key:secret@cloud_name` string |
   | `DEFAULT_FROM_EMAIL` | Your sender email (e.g., `no-reply@yourdomain.com`) |
   | `ADMIN_EMAIL` | Email address that receives booking/enquiry alerts |
   - `SECRET_KEY` is generated automatically by Render.
   - `RENDER_EXTERNAL_HOSTNAME` is injected automatically by Render and added to `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.
4. Click **Apply** and wait for `build.sh` to install packages, run `collectstatic`, run `migrate`, and run `seed_roles`.
5. Once live, verify:
   - `https://<your-app>.onrender.com/health/` returns `{"status": "ok", "database": "connected"}`
   - `https://<your-app>.onrender.com/` loads the luxury bridal homepage.

### Optional Email Setup (SMTP)
When you are ready to send real emails (e.g., Brevo / Gmail App Password / Resend SMTP), update these Render environment variables:
- `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`
- `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS=True`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`

*(Remember to rotate your old Mailtrap password first — never reuse previously exposed credentials.)*

## Step 5: Create Your Production Admin Account
Render's free tier does not include an interactive web shell. Run this **once from your local computer** pointing at Neon:

```powershell
$env:DJANGO_SETTINGS_MODULE='MyDemo.settings.prod'
$env:SECRET_KEY='temporary-local-cli-key-only'
$env:ALLOWED_HOSTS='localhost'
$env:DATABASE_URL='postgresql://<YOUR_NEON_CONNECTION_STRING>'
e:\Zindgi\ProjectOne\Demo\env\Scripts\python.exe Demo\MyDemo\manage.py createsuperuser
Remove-Item Env:DJANGO_SETTINGS_MODULE,Env:SECRET_KEY,Env:ALLOWED_HOSTS,Env:DATABASE_URL
```
*(Requires `psycopg[binary]` installed locally, or run it in a temporary venv.)*

## Step 6: Configure Business Details & Content
1. Sign in at `https://<your-app>.onrender.com/accounts/login/`.
2. Open **`/dashboard/admin/settings/`** and set:
   - Business name, phone, email, WhatsApp number (with country code, e.g., `9198XXXXXXXX`)
   - Instagram profile URL, studio address, Google Maps link & embed HTML
3. Add your services, portfolio photos, and testimonials — uploads are stored persistently on **Cloudinary**.

## Free-Tier Notes
- Render Free web services sleep after ~15 minutes of inactivity; the first request after sleep takes ~30–60 seconds.
- `/health/` keeps verification easy; avoid aggressive 1-minute pingers if you want to stay comfortably inside Neon free compute hours.
