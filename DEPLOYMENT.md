# Quick Deployment Guide - Heroku Workers

This guide will help you deploy both FREE and PAID worker apps to Heroku in under 30 minutes.

## Prerequisites Checklist

- [ ] VPS backend API is running and accessible via HTTPS
- [ ] PostgreSQL database is set up and accessible
- [ ] Heroku account created (free tier works)
- [ ] Heroku CLI installed (`brew install heroku/brew/heroku` or download from heroku.com)
- [ ] Google Drive folder created for uploads
- [ ] rclone configured with Google Drive access
- [ ] Git installed

## Step 1: Prepare Backend API (10 minutes)

### 1.1 Add Worker API Routes

Copy the worker routes to your backend:

```bash
cd /path/to/your/backend
cp heroku-workers/worker_api_routes.py webapp/routes/worker.py
```

### 1.2 Register Blueprint

Edit `webapp/app.py` and add:

```python
# Import worker blueprint
from webapp.routes.worker import worker_bp

# Register blueprint (add after other blueprints)
app.register_blueprint(worker_bp, url_prefix='/api/worker')
```

### 1.3 Generate Worker API Key

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

**Save this key** - you'll need it for both workers!

### 1.4 Set Environment Variable on VPS

```bash
# SSH to your VPS
ssh user@your-vps.com

# Add to your environment file
echo 'export WORKER_API_KEY="<your-generated-key>"' >> ~/.bashrc
source ~/.bashrc

# Or add to systemd service file if using systemd
sudo nano /etc/systemd/system/directtorrent.service
# Add: Environment="WORKER_API_KEY=<your-generated-key>"

# Restart your API
sudo systemctl restart directtorrent
```

### 1.5 Verify Worker API

```bash
curl -H "X-Worker-API-Key: <your-key>" https://your-vps.com/api/worker/health
# Should return: {"success": true, "message": "Worker API is healthy"}
```

## Step 2: Prepare rclone Configuration (5 minutes)

### 2.1 Configure rclone for Google Drive

If not already configured:

```bash
rclone config

# Choose option: n) New remote
# Name: gdrive
# Type: drive (Google Drive)
# Use service account: Yes (recommended) or No (for personal account)

# If using service account:
# - Upload your service account JSON
# - Enter team drive ID if applicable

# If using personal account:
# - Follow OAuth flow
# - Authorize rclone
```

### 2.2 Test rclone

```bash
# List files in your Google Drive
rclone lsd gdrive:

# Create test folder
rclone mkdir gdrive:DirectTorrent-Test

# Upload test file
echo "test" > test.txt
rclone copy test.txt gdrive:DirectTorrent-Test
```

### 2.3 Get Google Drive Folder ID

1. Create a folder in Google Drive called "DirectTorrent-Uploads"
2. Open the folder in your browser
3. Copy the folder ID from URL: `https://drive.google.com/drive/folders/<FOLDER_ID>`

### 2.4 Encode rclone Config

```bash
# On Mac/Linux
cat ~/.config/rclone/rclone.conf | base64 -w 0

# On Windows PowerShell
[Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes((Get-Content $env:USERPROFILE\.config\rclone\rclone.conf -Raw)))
```

**Save the output** - you'll need it for both workers!

## Step 3: Deploy FREE Worker (7 minutes)

### 3.1 Navigate to Worker Directory

```bash
cd heroku-workers
```

### 3.2 Create Heroku App

```bash
heroku login
heroku create your-app-name-free-worker

# Example: heroku create directtorrent-free-worker
```

### 3.3 Set Environment Variables

```bash
# Replace with your actual values
APP_NAME="your-app-name-free-worker"

heroku config:set WORKER_ROLE=FREE --app $APP_NAME
heroku config:set API_BASE_URL=https://your-vps.com/api --app $APP_NAME
heroku config:set API_KEY=<your-worker-api-key> --app $APP_NAME
heroku config:set GOOGLE_DRIVE_FOLDER_ID=<your-folder-id> --app $APP_NAME
heroku config:set RCLONE_CONFIG_BASE64=<your-base64-config> --app $APP_NAME
heroku config:set POLL_INTERVAL=10 --app $APP_NAME
heroku config:set MAX_CONCURRENT_JOBS=1 --app $APP_NAME
```

### 3.4 Add Buildpacks

```bash
heroku buildpacks:add https://github.com/rclone/heroku-buildpack-rclone.git --app $APP_NAME
heroku buildpacks:add heroku/python --app $APP_NAME
```

### 3.5 Deploy

```bash
git init
git add .
git commit -m "Deploy FREE worker"
heroku git:remote -a $APP_NAME
git push heroku main
```

### 3.6 Scale Worker

```bash
heroku ps:scale worker=1 --app $APP_NAME
```

### 3.7 Verify Deployment

```bash
# Check worker is running
heroku ps --app $APP_NAME

# View logs
heroku logs --tail --app $APP_NAME

# You should see:
# "Worker started - Role: FREE"
# "Polling API: https://your-vps.com/api"
```

## Step 4: Deploy PAID Worker (5 minutes)

### 4.1 Create Second Heroku App

```bash
heroku create your-app-name-paid-worker

# Example: heroku create directtorrent-paid-worker
```

### 4.2 Set Environment Variables

```bash
APP_NAME="your-app-name-paid-worker"

heroku config:set WORKER_ROLE=PAID --app $APP_NAME
heroku config:set API_BASE_URL=https://your-vps.com/api --app $APP_NAME
heroku config:set API_KEY=<same-worker-api-key> --app $APP_NAME
heroku config:set GOOGLE_DRIVE_FOLDER_ID=<same-folder-id> --app $APP_NAME
heroku config:set RCLONE_CONFIG_BASE64=<same-base64-config> --app $APP_NAME
heroku config:set POLL_INTERVAL=10 --app $APP_NAME
heroku config:set MAX_CONCURRENT_JOBS=3 --app $APP_NAME  # Higher for paid
```

### 4.3 Add Buildpacks

```bash
heroku buildpacks:add https://github.com/rclone/heroku-buildpack-rclone.git --app $APP_NAME
heroku buildpacks:add heroku/python --app $APP_NAME
```

### 4.4 Deploy

```bash
# Use same git repo, different remote
heroku git:remote -a $APP_NAME -r paid
git push paid main
```

### 4.5 Scale Worker

```bash
heroku ps:scale worker=1 --app $APP_NAME
```

### 4.6 Verify Deployment

```bash
heroku ps --app $APP_NAME
heroku logs --tail --app $APP_NAME

# You should see:
# "Worker started - Role: PAID"
```

## Step 5: Test End-to-End (3 minutes)

### 5.1 Create Test Job via API

```bash
# Login to your app
curl -X POST https://your-vps.com/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"your-password"}'

# Save the session cookie, then create a job
curl -X POST https://your-vps.com/api/torrents \
  -H "Content-Type: application/json" \
  -H "Cookie: session=<your-session-cookie>" \
  -d '{"url":"magnet:?xt=urn:btih:...<test-magnet-link>"}'
```

### 5.2 Monitor Worker Logs

```bash
# If free user, watch FREE worker
heroku logs --tail --app your-app-name-free-worker

# If paid user, watch PAID worker
heroku logs --tail --app your-app-name-paid-worker

# You should see:
# "Received job <id> (type: torrent)"
# "Processing torrent job <id>"
# "Adding magnet link to libtorrent session"
# "Metadata received, starting download..."
# "Job <id> progress: 10%..."
```

### 5.3 Check Job Status

```bash
curl https://your-vps.com/api/torrents/<job-id> \
  -H "Cookie: session=<your-session-cookie>"

# Should show:
# "status": "downloading"
# "progress": 50
# etc.
```

## Troubleshooting

### Workers not starting

```bash
# Check logs
heroku logs --tail --app your-app-name

# Common issues:
# 1. Missing environment variables
heroku config --app your-app-name

# 2. Buildpack order wrong
heroku buildpacks --app your-app-name
# Should show rclone BEFORE python

# 3. Worker not scaled
heroku ps:scale worker=1 --app your-app-name
```

### Workers not picking up jobs

```bash
# 1. Check worker role matches job app_role
heroku logs --grep "Worker started" --app your-app-name

# 2. Test API connectivity
heroku run bash --app your-app-name
curl -H "X-Worker-API-Key: $API_KEY" "$API_BASE_URL/worker/health"

# 3. Check for pending jobs in database
# SSH to VPS and run:
psql $DATABASE_URL -c "SELECT id, status, app_role FROM jobs WHERE status='pending';"
```

### rclone errors

```bash
# 1. Check rclone is installed
heroku run rclone version --app your-app-name

# 2. Test rclone config
heroku run rclone lsd gdrive: --app your-app-name

# 3. Verify folder permissions
# Make sure service account has access to folder
```

### Memory issues

```bash
# Reduce concurrent jobs
heroku config:set MAX_CONCURRENT_JOBS=1 --app your-app-name

# Or upgrade dyno
heroku ps:type professional-s --app your-app-name
```

## Post-Deployment Checklist

- [ ] Both workers running (check `heroku ps`)
- [ ] Both workers polling API (check logs)
- [ ] Test job completes successfully
- [ ] Files uploaded to Google Drive
- [ ] Job status updated in database
- [ ] User can see download links
- [ ] No errors in worker logs
- [ ] No errors in backend API logs

## Monitoring Setup (Optional)

### Enable Heroku Metrics

```bash
heroku addons:create heroku-redis:mini --app your-app-name-free-worker
heroku addons:create heroku-redis:mini --app your-app-name-paid-worker
```

### Set Up Log Drains

```bash
# Use Papertrail for log management
heroku addons:create papertrail --app your-app-name-free-worker
heroku addons:create papertrail --app your-app-name-paid-worker
```

### Set Up Alerts

In Heroku dashboard:
1. Go to app settings
2. Add email alerts for:
   - Worker crashes
   - Memory exceeded
   - High response time

## Scaling Guide

### When to Scale

Scale up when:
- Job queue is backing up
- Users reporting slow downloads
- Worker logs show "At max capacity" frequently

### How to Scale

**Horizontal (more dynos):**
```bash
heroku ps:scale worker=2 --app your-app-name-paid-worker
```

**Vertical (bigger dynos):**
```bash
heroku ps:type professional-m --app your-app-name-paid-worker
```

## Costs

**Free Tier:**
- 550 dyno hours/month (both workers = 1,100 hours needed)
- **Not enough** for 24/7 operation
- Good for testing only

**Hobby ($7/month per dyno):**
- FREE worker: $7/month
- PAID worker: $7/month
- **Total: $14/month** ✅ Recommended for small production

**Professional ($25+/month per dyno):**
- Better performance
- More memory
- Multiple concurrent jobs
- **Total: $50+/month** for production scale

## Next Steps

1. **Monitor for 24 hours** - Watch logs, check for errors
2. **Test with real users** - Have users test downloads
3. **Optimize settings** - Adjust POLL_INTERVAL and MAX_CONCURRENT_JOBS
4. **Set up monitoring** - Papertrail, New Relic, or Datadog
5. **Plan scaling** - Upgrade dynos as user base grows

## Support

If you encounter issues:

1. Check worker logs: `heroku logs --tail --app your-app-name`
2. Check backend API logs on VPS
3. Review troubleshooting section above
4. Check Heroku status page: status.heroku.com
5. Review full README.md for detailed documentation

---

**Deployment Complete!** 🎉

Your DirectTorrent workers are now processing torrents and mega downloads automatically!
