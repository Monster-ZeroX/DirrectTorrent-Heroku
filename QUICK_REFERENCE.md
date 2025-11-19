# Quick Reference - Heroku Workers

## 📋 Essential Commands

### Heroku App Management
```bash
# List all apps
heroku apps

# Check app status
heroku ps --app app-name

# View logs (live)
heroku logs --tail --app app-name

# View last 100 lines
heroku logs -n 100 --app app-name

# Restart app
heroku restart --app app-name

# Scale worker
heroku ps:scale worker=1 --app app-name

# Stop worker
heroku ps:scale worker=0 --app app-name
```

### Environment Variables
```bash
# List all config vars
heroku config --app app-name

# Set a config var
heroku config:set VAR_NAME=value --app app-name

# Get a specific config var
heroku config:get VAR_NAME --app app-name

# Unset a config var
heroku config:unset VAR_NAME --app app-name
```

### Deployment
```bash
# Deploy code
git push heroku main

# Deploy to specific app
git push paid main  # If using multiple remotes

# Force deploy
git push heroku main --force
```

### Debugging
```bash
# Run bash on dyno
heroku run bash --app app-name

# Test API connectivity
heroku run curl -H "X-Worker-API-Key: $API_KEY" "$API_BASE_URL/worker/health" --app app-name

# Check Python version
heroku run python --version --app app-name

# Check rclone
heroku run rclone version --app app-name
```

## 🔑 Environment Variables

### Required for Both Workers
| Variable | Example | Description |
|----------|---------|-------------|
| `API_BASE_URL` | `https://api.example.com/api` | Backend API URL |
| `API_KEY` | `xK3mP9vR8wN2qL5t...` | Worker API key (from backend) |
| `GOOGLE_DRIVE_FOLDER_ID` | `1XYZ123ABC...` | Drive folder ID |
| `RCLONE_CONFIG_BASE64` | `W3JlbW90ZV0...` | Base64 rclone config |

### FREE Worker Specific
```bash
WORKER_ROLE=FREE
MAX_CONCURRENT_JOBS=1
```

### PAID Worker Specific
```bash
WORKER_ROLE=PAID
MAX_CONCURRENT_JOBS=3
```

### Optional
```bash
POLL_INTERVAL=10           # Seconds between polls
DOWNLOAD_DIR=/tmp/downloads # Temp directory
INDEX_URL=https://index... # Index server URL
```

## 📊 Monitoring

### Check Worker Health
```bash
# Via API
curl -H "X-Worker-API-Key: YOUR_KEY" https://your-vps.com/api/worker/health

# Expected: {"success": true, "message": "Worker API is healthy"}
```

### Check Pending Jobs
```bash
# Via API
curl -H "X-Worker-API-Key: YOUR_KEY" \
     "https://your-vps.com/api/worker/jobs/next?worker_role=FREE"

# Via Database (on VPS)
psql $DATABASE_URL -c "SELECT COUNT(*) FROM jobs WHERE status='pending' AND app_role='FREE';"
```

### View Job Status
```bash
# On VPS
psql $DATABASE_URL -c "SELECT id, status, app_role, progress FROM jobs ORDER BY created_at DESC LIMIT 10;"
```

## 🐛 Troubleshooting Quick Fixes

### Worker Not Starting
```bash
# 1. Check logs
heroku logs --tail --app app-name

# 2. Verify config
heroku config --app app-name

# 3. Restart
heroku restart --app app-name

# 4. Check buildpacks order
heroku buildpacks --app app-name
# Should be: rclone THEN python
```

### Worker Not Picking Up Jobs
```bash
# 1. Check worker is running
heroku ps --app app-name

# 2. Test API
heroku run bash --app app-name
curl -H "X-Worker-API-Key: $API_KEY" "$API_BASE_URL/worker/jobs/next?worker_role=FREE"

# 3. Check for pending jobs
psql $DATABASE_URL -c "SELECT * FROM jobs WHERE status='pending' AND app_role='FREE';"

# 4. Verify API_KEY matches
echo $WORKER_API_KEY  # On VPS
heroku config:get API_KEY --app app-name  # Should match
```

### Upload Failures
```bash
# 1. Test rclone
heroku run rclone lsd gdrive: --app app-name

# 2. Check folder permissions
# Ensure service account has write access

# 3. Verify folder ID
heroku config:get GOOGLE_DRIVE_FOLDER_ID --app app-name
```

### Memory Crashes
```bash
# 1. Reduce concurrent jobs
heroku config:set MAX_CONCURRENT_JOBS=1 --app app-name

# 2. Check memory usage
heroku ps --app app-name

# 3. Upgrade dyno
heroku ps:type professional-s --app app-name
```

## 📈 Scaling

### Horizontal (More Dynos)
```bash
# Scale to 2 workers
heroku ps:scale worker=2 --app paid-worker

# Scale back to 1
heroku ps:scale worker=1 --app paid-worker
```

### Vertical (Bigger Dynos)
```bash
# Upgrade to professional-s
heroku ps:type professional-s --app paid-worker

# Back to hobby
heroku ps:type hobby --app paid-worker
```

### Optimize Concurrent Jobs
```bash
# FREE worker (limited resources)
heroku config:set MAX_CONCURRENT_JOBS=1 --app free-worker

# PAID worker (more resources)
heroku config:set MAX_CONCURRENT_JOBS=3 --app paid-worker

# Professional dyno
heroku config:set MAX_CONCURRENT_JOBS=5 --app paid-worker
```

## 🔧 Common Tasks

### Update Worker Code
```bash
cd heroku-workers
git add .
git commit -m "Update worker code"
git push heroku main  # FREE worker
git push paid main    # PAID worker
```

### Rotate API Key
```bash
# 1. Generate new key
python -c "import secrets; print(secrets.token_urlsafe(32))"

# 2. Update backend
export WORKER_API_KEY=new-key
sudo systemctl restart directtorrent

# 3. Update workers
heroku config:set API_KEY=new-key --app free-worker
heroku config:set API_KEY=new-key --app paid-worker

# 4. Restart workers
heroku restart --app free-worker
heroku restart --app paid-worker
```

### Update rclone Config
```bash
# 1. Edit local rclone config
rclone config

# 2. Encode to base64
cat ~/.config/rclone/rclone.conf | base64 -w 0

# 3. Update Heroku
heroku config:set RCLONE_CONFIG_BASE64=<new-base64> --app free-worker
heroku config:set RCLONE_CONFIG_BASE64=<new-base64> --app paid-worker

# 4. Restart
heroku restart --app free-worker
heroku restart --app paid-worker
```

### View Costs
```bash
# Check current usage
heroku ps --app free-worker
heroku ps --app paid-worker

# View billing
heroku billing
```

## 📞 Quick Links

### Heroku Dashboard
- FREE worker: `https://dashboard.heroku.com/apps/your-free-worker-name`
- PAID worker: `https://dashboard.heroku.com/apps/your-paid-worker-name`

### Backend API Endpoints
- Health: `https://your-vps.com/api/worker/health`
- Next job: `https://your-vps.com/api/worker/jobs/next?worker_role=FREE`
- Update status: `PUT https://your-vps.com/api/worker/jobs/{id}/status`
- Update files: `PUT https://your-vps.com/api/worker/jobs/{id}/files`

### Documentation Files
- Main docs: `README.md`
- Deployment: `DEPLOYMENT.md`
- Backend setup: `BACKEND_INTEGRATION.md`
- Architecture: `SYSTEM_OVERVIEW.md`
- Checklist: `CHECKLIST.md`

## 💡 Tips

1. **Always check logs first** when debugging
2. **Use `heroku run bash`** to test things interactively
3. **Keep API keys secure** - never commit to git
4. **Monitor costs** - check Heroku dashboard monthly
5. **Scale gradually** - start with 1 dyno, scale as needed
6. **Test locally first** - use .env file for local testing
7. **Set up alerts** - Heroku can email you on errors
8. **Rotate keys periodically** - good security practice
9. **Monitor Google Drive** - watch storage usage
10. **Document changes** - keep track of config changes

## 🚨 Emergency Commands

### Worker Down - Quick Recovery
```bash
heroku restart --app app-name
heroku ps:scale worker=1 --app app-name
heroku logs --tail --app app-name  # Check for errors
```

### Too Many Failed Jobs
```bash
# Check database for failed jobs
psql $DATABASE_URL -c "SELECT COUNT(*) FROM jobs WHERE status='failed';"

# View error messages
psql $DATABASE_URL -c "SELECT id, error_message FROM jobs WHERE status='failed' ORDER BY created_at DESC LIMIT 10;"

# Reset specific job to retry
psql $DATABASE_URL -c "UPDATE jobs SET status='pending', error_message=NULL WHERE id=123;"
```

### Out of Memory
```bash
heroku restart --app app-name
heroku config:set MAX_CONCURRENT_JOBS=1 --app app-name
heroku ps:type professional-s --app app-name  # If budget allows
```

---

**Keep this file handy for quick reference!** 📌
