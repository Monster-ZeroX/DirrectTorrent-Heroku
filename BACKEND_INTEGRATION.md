# Backend Integration Instructions

This file explains how to integrate the worker API routes into your existing DirectTorrent backend.

## Step 1: Copy Worker Routes

Copy the worker API routes file to your backend:

```bash
# From the heroku-workers directory
cp worker_api_routes.py ../webapp/routes/worker.py
```

Or manually create the file at `webapp/routes/worker.py` with the contents from `worker_api_routes.py`.

## Step 2: Register Blueprint

Edit `webapp/app.py` and add the worker blueprint:

### Find this section (around line 40-60):
```python
# Register blueprints
from webapp.routes.auth import auth_bp
from webapp.routes.torrents import torrents_bp
from webapp.routes.payments import payments_bp
from webapp.routes.admin import admin_bp
from webapp.routes.health import health_bp

app.register_blueprint(auth_bp, url_prefix='/api/auth')
app.register_blueprint(torrents_bp, url_prefix='/api/torrents')
app.register_blueprint(payments_bp, url_prefix='/api/payments')
app.register_blueprint(admin_bp, url_prefix='/api/admin')
app.register_blueprint(health_bp, url_prefix='/api/health')
```

### Add the worker blueprint:
```python
# Register blueprints
from webapp.routes.auth import auth_bp
from webapp.routes.torrents import torrents_bp
from webapp.routes.payments import payments_bp
from webapp.routes.admin import admin_bp
from webapp.routes.health import health_bp
from webapp.routes.worker import worker_bp  # ← ADD THIS LINE

app.register_blueprint(auth_bp, url_prefix='/api/auth')
app.register_blueprint(torrents_bp, url_prefix='/api/torrents')
app.register_blueprint(payments_bp, url_prefix='/api/payments')
app.register_blueprint(admin_bp, url_prefix='/api/admin')
app.register_blueprint(health_bp, url_prefix='/api/health')
app.register_blueprint(worker_bp, url_prefix='/api/worker')  # ← ADD THIS LINE
```

## Step 3: Set Worker API Key

### Generate a secure API key:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

**Example output:** `xK3mP9vR8wN2qL5tY7jF4hD6gS1aE0cB9uV8xZ2mN4kL`

**Save this key!** You'll need it for both:
1. Backend environment variable
2. Heroku worker configuration

### Add to backend environment:

**If using systemd service:**
```bash
sudo nano /etc/systemd/system/directtorrent.service
```

Add under `[Service]`:
```ini
Environment="WORKER_API_KEY=xK3mP9vR8wN2qL5tY7jF4hD6gS1aE0cB9uV8xZ2mN4kL"
```

Save and restart:
```bash
sudo systemctl daemon-reload
sudo systemctl restart directtorrent
```

**If using .env file:**
```bash
echo 'WORKER_API_KEY=xK3mP9vR8wN2qL5tY7jF4hD6gS1aE0cB9uV8xZ2mN4kL' >> .env
```

Restart your app:
```bash
# Depends on your deployment method
sudo systemctl restart directtorrent
# or
pm2 restart directtorrent
# or
kill -HUP $(cat /var/run/directtorrent.pid)
```

**If using Docker:**
```bash
docker run -e WORKER_API_KEY=xK3mP9vR8wN2qL5tY7jF4hD6gS1aE0cB9uV8xZ2mN4kL ...
```

**If using Heroku (for backend):**
```bash
heroku config:set WORKER_API_KEY=xK3mP9vR8wN2qL5tY7jF4hD6gS1aE0cB9uV8xZ2mN4kL --app your-backend-app
```

## Step 4: Verify Integration

### Test worker health endpoint:

```bash
curl -H "X-Worker-API-Key: YOUR_API_KEY" https://your-vps.com/api/worker/health
```

**Expected response:**
```json
{
  "success": true,
  "message": "Worker API is healthy"
}
```

**If you get 401 Unauthorized:**
- Check WORKER_API_KEY is set in environment
- Verify you're using the correct key in header
- Restart your backend application

**If you get 404 Not Found:**
- Verify blueprint is registered in app.py
- Check file exists at webapp/routes/worker.py
- Restart your backend application

### Test job fetching:

```bash
curl -H "X-Worker-API-Key: YOUR_API_KEY" \
     "https://your-vps.com/api/worker/jobs/next?worker_role=FREE"
```

**Expected response (no jobs):**
```json
{
  "success": true,
  "data": {
    "job": null
  }
}
```

**Expected response (with pending job):**
```json
{
  "success": true,
  "data": {
    "job": {
      "id": 123,
      "job_type": "torrent",
      "url": "magnet:?xt=...",
      "status": "pending",
      "app_role": "FREE",
      ...
    }
  }
}
```

## Step 5: Create Test Job

Create a test job to verify the complete flow:

```bash
# 1. Login to get session
curl -X POST https://your-vps.com/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"your-password"}' \
  -c cookies.txt

# 2. Create a torrent job
curl -X POST https://your-vps.com/api/torrents \
  -H "Content-Type: application/json" \
  -b cookies.txt \
  -d '{"url":"magnet:?xt=urn:btih:..."}'

# 3. Check it's in the database with app_role
# SSH to your VPS and run:
psql $DATABASE_URL -c "SELECT id, user_id, status, app_role FROM jobs ORDER BY created_at DESC LIMIT 5;"
```

**Expected output:**
```
 id  | user_id | status  | app_role
-----+---------+---------+----------
 123 |       1 | pending | FREE
```

If user is paid (plan_type = 'basic', 'pro', or 'unlimited'):
```
 id  | user_id | status  | app_role
-----+---------+---------+----------
 124 |       5 | pending | PAID
```

## Step 6: Test Worker API Endpoints

### Update job status:

```bash
curl -X PUT https://your-vps.com/api/worker/jobs/123/status \
  -H "Content-Type: application/json" \
  -H "X-Worker-API-Key: YOUR_API_KEY" \
  -d '{
    "status": "downloading",
    "progress": 50,
    "downloaded_size": 524288000
  }'
```

**Expected response:**
```json
{
  "success": true,
  "data": {
    "job": {
      "id": 123,
      "status": "downloading",
      "progress": 50,
      "downloaded_size": 524288000,
      ...
    }
  }
}
```

### Update job files:

```bash
curl -X PUT https://your-vps.com/api/worker/jobs/123/files \
  -H "Content-Type: application/json" \
  -H "X-Worker-API-Key: YOUR_API_KEY" \
  -d '{
    "files": [
      {
        "file_name": "video.mp4",
        "file_path": "video.mp4",
        "drive_file_id": "1ABC123",
        "gdrive_link": "https://drive.google.com/file/d/1ABC123/view",
        "index_link": ""
      }
    ]
  }'
```

**Expected response:**
```json
{
  "success": true,
  "data": {
    "files_updated": 1
  }
}
```

## Troubleshooting

### Issue: 500 Internal Server Error

**Check backend logs:**
```bash
# If using systemd
sudo journalctl -u directtorrent -n 50

# If using pm2
pm2 logs directtorrent

# If using Docker
docker logs your-container-name
```

**Common causes:**
- WORKER_API_KEY not set in environment
- Blueprint import error
- Database connection issue

### Issue: 401 Unauthorized

**Verify API key:**
```bash
# Check environment variable is set
echo $WORKER_API_KEY

# Or check in Python
python -c "import os; print(os.getenv('WORKER_API_KEY', 'NOT SET'))"
```

**Verify header:**
- Use `X-Worker-API-Key` (with dashes, capital letters)
- Include the exact key from environment
- No extra spaces or quotes

### Issue: 404 Not Found

**Check blueprint registration:**
```bash
# Verify file exists
ls -la webapp/routes/worker.py

# Check app.py has import
grep "from webapp.routes.worker import worker_bp" webapp/app.py

# Check blueprint is registered
grep "register_blueprint(worker_bp" webapp/app.py
```

**Restart backend:**
```bash
sudo systemctl restart directtorrent
```

### Issue: Jobs not being fetched

**Check database:**
```bash
psql $DATABASE_URL -c "SELECT COUNT(*) FROM jobs WHERE status='pending';"
```

**Check app_role:**
```bash
psql $DATABASE_URL -c "SELECT id, status, app_role FROM jobs WHERE status='pending';"
```

**Verify query parameter:**
```bash
# Make sure worker_role matches app_role in database
curl -H "X-Worker-API-Key: YOUR_KEY" \
     "https://your-vps.com/api/worker/jobs/next?worker_role=FREE"
```

## Security Checklist

- [ ] WORKER_API_KEY is strong (32+ characters)
- [ ] WORKER_API_KEY is set in environment (not hardcoded)
- [ ] Backend accessible via HTTPS only
- [ ] API key not committed to git
- [ ] Different keys for production and development
- [ ] Workers authenticate with X-Worker-API-Key header
- [ ] No direct database access from workers

## Next Steps

After verifying integration:

1. ✅ Deploy FREE Heroku worker (see DEPLOYMENT.md)
2. ✅ Deploy PAID Heroku worker (see DEPLOYMENT.md)
3. ✅ Test end-to-end job processing
4. ✅ Monitor worker and backend logs
5. ✅ Set up alerts for failures

## Integration Complete! ✅

Your backend is now ready to work with the Heroku workers. The workers will:
- Poll for pending jobs
- Download torrents/mega files
- Upload to Google Drive
- Update job status in your database
- All automatically! 🎉

Proceed to DEPLOYMENT.md to deploy the Heroku workers.
