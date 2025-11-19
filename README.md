# DirectTorrent Heroku Workers

This project contains the Heroku worker applications that process torrent and Mega.nz downloads for the DirectTorrent API backend.

## Overview

The DirectTorrent system uses **two separate Heroku worker apps**:

1. **FREE Worker** - Processes jobs for free-tier users (app_role='FREE')
2. **PAID Worker** - Processes jobs for paid users (app_role='PAID')

This separation ensures:
- Free users don't consume paid processing resources
- Paid users get priority and faster processing
- Better resource management and scaling

## Architecture

```
VPS Backend API (PostgreSQL)
         ↓
    Creates Jobs
         ↓
   ┌─────┴─────┐
   ↓           ↓
FREE Worker  PAID Worker
(Heroku)     (Heroku)
   ↓           ↓
Polls for     Polls for
app_role=     app_role=
'FREE' jobs   'PAID' jobs
   ↓           ↓
Downloads     Downloads
Torrents/     Torrents/
Mega files    Mega files
   ↓           ↓
Uploads to    Uploads to
Google Drive  Google Drive
   ↓           ↓
Updates job   Updates job
status in API status in API
```

## Features

✅ **Torrent Processing** - Download torrents using libtorrent
✅ **Mega.nz Support** - Download from Mega.nz using mega.py
✅ **Google Drive Upload** - Upload files using rclone
✅ **File Selection** - Support for selecting specific files from multi-file torrents
✅ **Progress Tracking** - Real-time progress updates to backend API
✅ **Auto Cleanup** - Automatically cleans up temporary files after upload
✅ **Concurrent Jobs** - Configurable concurrent job processing
✅ **Role-based Processing** - FREE and PAID workers handle different user tiers

## Prerequisites

1. **VPS Backend API** - Running and accessible via HTTPS
2. **Heroku Account** - Free or paid tier
3. **Google Drive** - Folder ID for uploads
4. **rclone Configuration** - Configured for Google Drive access

## Setup Instructions

### 1. Backend API Setup

First, add the worker API routes to your backend:

```bash
# Copy the worker API routes file to your backend
cp worker_api_routes.py ../webapp/routes/worker.py
```

Then register the blueprint in your backend `webapp/app.py`:

```python
# In webapp/app.py
from webapp.routes.worker import worker_bp

# Register blueprint
app.register_blueprint(worker_bp, url_prefix='/api/worker')
```

Add the worker API key to your backend's environment variables:

```bash
# On your VPS
export WORKER_API_KEY="your-secure-random-key-here"
```

**Generate a secure API key:**
```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

### 2. Deploy FREE Worker to Heroku

```bash
# Clone this directory
cd heroku-workers

# Create Heroku app for FREE worker
heroku create your-app-name-free-worker

# Set environment variables
heroku config:set WORKER_ROLE=FREE --app your-app-name-free-worker
heroku config:set API_BASE_URL=https://your-vps.com/api --app your-app-name-free-worker
heroku config:set API_KEY=your-secure-random-key-here --app your-app-name-free-worker
heroku config:set GOOGLE_DRIVE_FOLDER_ID=your-folder-id --app your-app-name-free-worker
heroku config:set POLL_INTERVAL=10 --app your-app-name-free-worker
heroku config:set MAX_CONCURRENT_JOBS=1 --app your-app-name-free-worker

# Set rclone config (base64 encoded)
# First, encode your rclone.conf:
# cat rclone.conf | base64 -w 0
heroku config:set RCLONE_CONFIG_BASE64=<base64-encoded-config> --app your-app-name-free-worker

# Add buildpacks for rclone and python
heroku buildpacks:add https://github.com/rclone/heroku-buildpack-rclone.git --app your-app-name-free-worker
heroku buildpacks:add heroku/python --app your-app-name-free-worker

# Deploy
git init
git add .
git commit -m "Deploy FREE worker"
heroku git:remote -a your-app-name-free-worker
git push heroku main

# Scale the worker
heroku ps:scale worker=1 --app your-app-name-free-worker
```

### 3. Deploy PAID Worker to Heroku

```bash
# Create Heroku app for PAID worker
heroku create your-app-name-paid-worker

# Set environment variables (WORKER_ROLE=PAID and higher MAX_CONCURRENT_JOBS)
heroku config:set WORKER_ROLE=PAID --app your-app-name-paid-worker
heroku config:set API_BASE_URL=https://your-vps.com/api --app your-app-name-paid-worker
heroku config:set API_KEY=your-secure-random-key-here --app your-app-name-paid-worker
heroku config:set GOOGLE_DRIVE_FOLDER_ID=your-folder-id --app your-app-name-paid-worker
heroku config:set POLL_INTERVAL=10 --app your-app-name-paid-worker
heroku config:set MAX_CONCURRENT_JOBS=3 --app your-app-name-paid-worker

# Set rclone config
heroku config:set RCLONE_CONFIG_BASE64=<base64-encoded-config> --app your-app-name-paid-worker

# Add buildpacks
heroku buildpacks:add https://github.com/rclone/heroku-buildpack-rclone.git --app your-app-name-paid-worker
heroku buildpacks:add heroku/python --app your-app-name-paid-worker

# Deploy (using same code)
heroku git:remote -a your-app-name-paid-worker
git push heroku main

# Scale the worker
heroku ps:scale worker=1 --app your-app-name-paid-worker
```

## Configuration

### Environment Variables

| Variable | Required | Description | Example |
|----------|----------|-------------|---------|
| `WORKER_ROLE` | **Yes** | Worker role: FREE or PAID | `FREE` |
| `API_BASE_URL` | **Yes** | Backend API URL | `https://api.example.com/api` |
| `API_KEY` | **Yes** | Worker API authentication key | `abc123...` |
| `GOOGLE_DRIVE_FOLDER_ID` | **Yes** | Google Drive folder ID for uploads | `1XYZ...` |
| `RCLONE_CONFIG_BASE64` | **Yes** | Base64-encoded rclone.conf | `W3JlbW90ZV0...` |
| `POLL_INTERVAL` | No | Seconds between polling (default: 10) | `10` |
| `MAX_CONCURRENT_JOBS` | No | Max concurrent jobs (default: 1 for FREE, 3 for PAID) | `1` |
| `DOWNLOAD_DIR` | No | Temp download directory (default: /tmp/downloads) | `/tmp/downloads` |
| `INDEX_URL` | No | Optional index server URL for direct links | `https://index.example.com` |

### rclone Configuration

**Option 1: Using Service Account (Recommended)**

1. Create a Google Cloud service account
2. Download the JSON key file
3. Configure rclone with service account:

```bash
rclone config create gdrive drive \
  service_account_file /path/to/service-account.json \
  team_drive your-team-drive-id
```

4. Encode and set:

```bash
cat ~/.config/rclone/rclone.conf | base64 -w 0
heroku config:set RCLONE_CONFIG_BASE64=<output> --app your-app-name
```

**Option 2: Using OAuth (Not recommended for Heroku)**

OAuth requires browser authentication which doesn't work well on Heroku. Use service account instead.

## How It Works

### Job Flow

1. **User creates download** via backend API
2. **Backend assigns app_role** based on user's plan:
   - Free users → `app_role = 'FREE'`
   - Paid users → `app_role = 'PAID'`
3. **Worker polls** for jobs matching its `WORKER_ROLE`
4. **Worker downloads** torrent/mega files
5. **Worker uploads** to Google Drive
6. **Worker updates** job status and file links
7. **User sees** download links in the app

### Worker Polling

Workers continuously poll the backend API endpoint:
```
GET /api/worker/jobs/next?worker_role=FREE
```

Backend returns the oldest pending job with matching `app_role`.

### Progress Updates

Workers update progress during download:
```
PUT /api/worker/jobs/{job_id}/status
{
  "status": "downloading",
  "progress": 50,
  "downloaded_size": 524288000
}
```

### File Updates

After upload, workers update file links:
```
PUT /api/worker/jobs/{job_id}/files
{
  "files": [
    {
      "file_name": "video.mp4",
      "drive_file_id": "1ABC...",
      "gdrive_link": "https://drive.google.com/file/d/1ABC.../view",
      "index_link": "https://index.example.com/video.mp4"
    }
  ]
}
```

## Monitoring

### View Worker Logs

```bash
# FREE worker
heroku logs --tail --app your-app-name-free-worker

# PAID worker
heroku logs --tail --app your-app-name-paid-worker
```

### Check Worker Status

```bash
# FREE worker
heroku ps --app your-app-name-free-worker

# PAID worker
heroku ps --app your-app-name-paid-worker
```

### Restart Workers

```bash
# FREE worker
heroku restart --app your-app-name-free-worker

# PAID worker
heroku restart --app your-app-name-paid-worker
```

## Scaling

### Horizontal Scaling

Run multiple worker dynos for better throughput:

```bash
# Scale to 2 worker dynos
heroku ps:scale worker=2 --app your-app-name-paid-worker
```

**Note:** Each dyno will process `MAX_CONCURRENT_JOBS` simultaneously.

### Resource Tiers

**Free Tier:**
- 550 dyno hours/month
- Good for testing
- Sleeps after 30 mins inactivity

**Hobby ($7/month):**
- Always-on dynos
- No sleep
- Good for production

**Professional ($25-500/month):**
- More memory (2.5GB - 14GB)
- Better performance
- Multiple dynos

## Troubleshooting

### Worker not picking up jobs

1. **Check worker is running:**
   ```bash
   heroku ps --app your-app-name
   ```

2. **Check logs for errors:**
   ```bash
   heroku logs --tail --app your-app-name
   ```

3. **Verify environment variables:**
   ```bash
   heroku config --app your-app-name
   ```

4. **Test API connectivity:**
   ```bash
   heroku run bash --app your-app-name
   curl -H "X-Worker-API-Key: $API_KEY" "$API_BASE_URL/worker/health"
   ```

### Download failures

1. **Check libtorrent is working:**
   ```bash
   heroku run python -c "import libtorrent; print(libtorrent.version)" --app your-app-name
   ```

2. **Check mega.py is working:**
   ```bash
   heroku run python -c "from mega import Mega; print('OK')" --app your-app-name
   ```

3. **Check disk space:**
   ```bash
   heroku run df -h --app your-app-name
   ```

### Upload failures

1. **Check rclone is installed:**
   ```bash
   heroku run rclone version --app your-app-name
   ```

2. **Test rclone config:**
   ```bash
   heroku run rclone lsd gdrive: --app your-app-name
   ```

3. **Check Google Drive permissions:**
   - Verify service account has access to folder
   - Check folder ID is correct

### Memory issues

If workers crash due to memory:

1. **Reduce MAX_CONCURRENT_JOBS:**
   ```bash
   heroku config:set MAX_CONCURRENT_JOBS=1 --app your-app-name
   ```

2. **Upgrade dyno tier:**
   ```bash
   heroku ps:type professional-s --app your-app-name
   ```

## API Endpoints (Backend)

These endpoints must be implemented in your backend API:

### GET /api/worker/jobs/next

Fetch next pending job for worker role.

**Query Params:**
- `worker_role`: FREE or PAID

**Response:**
```json
{
  "success": true,
  "data": {
    "job": {
      "id": 123,
      "job_type": "torrent",
      "url": "magnet:?xt=...",
      "app_role": "FREE",
      "status": "pending",
      "files": [...]
    }
  }
}
```

### PUT /api/worker/jobs/{job_id}/status

Update job status and progress.

**Body:**
```json
{
  "status": "downloading",
  "progress": 50,
  "downloaded_size": 524288000,
  "error_message": "..." // optional
}
```

### PUT /api/worker/jobs/{job_id}/files

Update job files with Google Drive links.

**Body:**
```json
{
  "files": [
    {
      "file_name": "video.mp4",
      "file_path": "folder/video.mp4",
      "drive_file_id": "1ABC...",
      "gdrive_link": "https://drive.google.com/file/d/1ABC.../view",
      "index_link": "https://index.example.com/video.mp4"
    }
  ]
}
```

### PUT /api/worker/jobs/{job_id}/folder

Update job's Google Drive folder.

**Body:**
```json
{
  "drive_folder_id": "1XYZ...",
  "drive_folder_url": "https://drive.google.com/drive/folders/1XYZ..."
}
```

## Security

### API Key Protection

- Use strong random API keys (32+ characters)
- Never commit API keys to git
- Rotate keys periodically
- Use different keys for different environments

### Network Security

- Workers communicate with backend over HTTPS
- API key sent in `X-Worker-API-Key` header
- Backend validates API key on every request

## Performance Tips

1. **Use Professional dynos** for paid workers (better CPU/memory)
2. **Set appropriate MAX_CONCURRENT_JOBS** (don't exceed dyno memory)
3. **Use service account** for rclone (faster than OAuth)
4. **Enable Google Drive caching** in rclone config
5. **Monitor dyno metrics** with Heroku metrics addon

## Cost Estimation

### Free Tier (550 hours/month)
- 1 worker dyno running 24/7 = 720 hours
- **Not enough** for continuous operation
- Good for testing only

### Hobby Tier ($7/month per dyno)
- FREE worker: $7/month
- PAID worker: $7/month
- **Total: $14/month**
- Always-on, good for small-scale production

### Professional Tier ($25-500/month per dyno)
- Better for high-traffic production
- Multiple concurrent jobs
- Better performance

## License

Same as parent DirectTorrent project.

## Support

For issues or questions:
1. Check troubleshooting section above
2. Review Heroku logs
3. Check backend API logs
4. Contact project maintainer
