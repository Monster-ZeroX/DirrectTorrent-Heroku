# DirectTorrent Workers - Deployment Checklist

Use this checklist to track your deployment progress.

## ✅ Backend Integration

- [ ] Copied `worker_api_routes.py` to `webapp/routes/worker.py`
- [ ] Added worker blueprint import to `webapp/app.py`
- [ ] Registered worker blueprint with `/api/worker` prefix
- [ ] Generated secure WORKER_API_KEY (32+ characters)
- [ ] Set WORKER_API_KEY in backend environment
- [ ] Restarted backend application
- [ ] Tested health endpoint: `curl -H "X-Worker-API-Key: KEY" https://your-vps.com/api/worker/health`
- [ ] Got `{"success": true}` response
- [ ] Tested jobs endpoint: `curl -H "X-Worker-API-Key: KEY" https://your-vps.com/api/worker/jobs/next?worker_role=FREE`
- [ ] Got valid JSON response (job or null)

## ✅ Google Drive Setup

- [ ] Installed rclone on local machine
- [ ] Configured rclone with Google Drive (`rclone config`)
- [ ] Created Google Drive folder for uploads
- [ ] Copied folder ID from URL
- [ ] Tested rclone: `rclone lsd gdrive:`
- [ ] Encoded rclone.conf to base64: `cat ~/.config/rclone/rclone.conf | base64 -w 0`
- [ ] Saved base64 config for Heroku

## ✅ Heroku Account & CLI

- [ ] Created Heroku account (or logged in)
- [ ] Installed Heroku CLI
- [ ] Logged in: `heroku login`
- [ ] Verified CLI works: `heroku apps`

## ✅ FREE Worker Deployment

- [ ] Created Heroku app: `heroku create app-name-free-worker`
- [ ] Set WORKER_ROLE=FREE
- [ ] Set API_BASE_URL (your VPS URL)
- [ ] Set API_KEY (same as backend WORKER_API_KEY)
- [ ] Set GOOGLE_DRIVE_FOLDER_ID
- [ ] Set RCLONE_CONFIG_BASE64
- [ ] Set POLL_INTERVAL=10
- [ ] Set MAX_CONCURRENT_JOBS=1
- [ ] Added rclone buildpack: `heroku buildpacks:add https://github.com/rclone/heroku-buildpack-rclone.git`
- [ ] Added python buildpack: `heroku buildpacks:add heroku/python`
- [ ] Initialized git: `git init`
- [ ] Added files: `git add .`
- [ ] Committed: `git commit -m "Deploy FREE worker"`
- [ ] Added remote: `heroku git:remote -a app-name-free-worker`
- [ ] Pushed to Heroku: `git push heroku main`
- [ ] Build succeeded (no errors)
- [ ] Scaled worker: `heroku ps:scale worker=1 --app app-name-free-worker`
- [ ] Worker is running: `heroku ps --app app-name-free-worker` shows "worker.1: up"
- [ ] Checked logs: `heroku logs --tail --app app-name-free-worker`
- [ ] Saw "Worker started - Role: FREE"
- [ ] Saw "Polling API: https://your-vps.com/api"
- [ ] No errors in logs

## ✅ PAID Worker Deployment

- [ ] Created Heroku app: `heroku create app-name-paid-worker`
- [ ] Set WORKER_ROLE=PAID
- [ ] Set API_BASE_URL (same as FREE worker)
- [ ] Set API_KEY (same as FREE worker)
- [ ] Set GOOGLE_DRIVE_FOLDER_ID (same as FREE worker)
- [ ] Set RCLONE_CONFIG_BASE64 (same as FREE worker)
- [ ] Set POLL_INTERVAL=10
- [ ] Set MAX_CONCURRENT_JOBS=3
- [ ] Added rclone buildpack
- [ ] Added python buildpack
- [ ] Added remote: `heroku git:remote -a app-name-paid-worker -r paid`
- [ ] Pushed to Heroku: `git push paid main`
- [ ] Build succeeded
- [ ] Scaled worker: `heroku ps:scale worker=1 --app app-name-paid-worker`
- [ ] Worker is running
- [ ] Checked logs: saw "Worker started - Role: PAID"
- [ ] No errors in logs

## ✅ Testing

### Backend Testing
- [ ] Created test user (free plan)
- [ ] Logged in via API
- [ ] Created test torrent job
- [ ] Verified job in database has app_role='FREE'
- [ ] Created test user (paid plan)
- [ ] Created test torrent job
- [ ] Verified job in database has app_role='PAID'

### FREE Worker Testing
- [ ] FREE worker picked up job (saw in logs: "Received job X")
- [ ] Saw "Processing torrent job X" in logs
- [ ] Saw progress updates in logs (10%, 20%, etc.)
- [ ] Job status updated in database to 'downloading'
- [ ] Job progress updated in database
- [ ] Download completed
- [ ] Files uploaded to Google Drive
- [ ] Job status updated to 'completed' in database
- [ ] Job files updated with gdrive_link
- [ ] User can see download links
- [ ] Links work and files downloadable
- [ ] No errors in worker logs
- [ ] No errors in backend logs

### PAID Worker Testing
- [ ] PAID worker picked up job for paid user
- [ ] Processing completed successfully
- [ ] Files uploaded to Google Drive
- [ ] Job completed
- [ ] User can access files
- [ ] No errors

### Multi-Job Testing
- [ ] Created multiple jobs for free users
- [ ] FREE worker processed them one at a time
- [ ] Created multiple jobs for paid users
- [ ] PAID worker processed up to 3 concurrently
- [ ] All jobs completed successfully

## ✅ Monitoring Setup

- [ ] Bookmarked FREE worker logs URL
- [ ] Bookmarked PAID worker logs URL
- [ ] Set up email alerts in Heroku dashboard (optional)
- [ ] Added log drain (Papertrail/Logentries) (optional)
- [ ] Set up uptime monitoring (optional)
- [ ] Created monitoring dashboard (optional)

## ✅ Documentation

- [ ] Read README.md
- [ ] Read DEPLOYMENT.md
- [ ] Read BACKEND_INTEGRATION.md
- [ ] Read SYSTEM_OVERVIEW.md
- [ ] Understood worker architecture
- [ ] Understood job flow
- [ ] Bookmarked troubleshooting sections

## ✅ Post-Deployment

- [ ] Monitored workers for 1 hour - no errors
- [ ] Monitored workers for 24 hours - stable
- [ ] Tested under load (multiple concurrent jobs)
- [ ] Verified Google Drive storage usage
- [ ] Verified Heroku dyno usage
- [ ] Verified backend API performance
- [ ] Optimized MAX_CONCURRENT_JOBS if needed
- [ ] Optimized POLL_INTERVAL if needed
- [ ] Documented any custom changes

## ✅ Production Readiness

- [ ] Both workers running 24/7
- [ ] No memory crashes
- [ ] No disk space issues
- [ ] No network errors
- [ ] Jobs processing reliably
- [ ] Users receiving download links
- [ ] Google Drive uploads working
- [ ] Performance is acceptable
- [ ] Costs are within budget
- [ ] Scaling plan documented
- [ ] Backup/recovery plan documented

## ✅ Security Checklist

- [ ] WORKER_API_KEY is strong (32+ characters)
- [ ] API key not in git history
- [ ] rclone config not in git history
- [ ] .env file in .gitignore
- [ ] All communication over HTTPS
- [ ] No hardcoded credentials in code
- [ ] Service account permissions minimal
- [ ] Google Drive folder permissions correct
- [ ] Heroku config vars secure
- [ ] Backend API protected

## ✅ Cost Tracking

**Heroku Costs:**
- FREE Worker: $____/month (Hobby tier)
- PAID Worker: $____/month (Hobby tier)

**Google Drive Costs:**
- Storage Plan: $____/month
- Current Usage: ____ GB

**Total Monthly Cost: $____/month**

**Budget Status:** ✅ Within budget / ⚠️ Need to optimize / ❌ Over budget

## 🎉 Deployment Status

**Overall Status:** 
- [ ] ✅ Fully deployed and tested
- [ ] ⚠️ Deployed but needs monitoring
- [ ] ❌ Issues to resolve

**Next Steps:**
1. _________________________________
2. _________________________________
3. _________________________________

**Notes:**
_____________________________________________
_____________________________________________
_____________________________________________

---

**Deployment Date:** _______________
**Deployed By:** _______________
**Backend URL:** _______________
**FREE Worker URL:** _______________
**PAID Worker URL:** _______________
