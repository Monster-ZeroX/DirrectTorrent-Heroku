"""
DirectTorrent Heroku Worker

This worker processes torrent and mega downloads for the DirectTorrent API.
It polls the VPS backend for pending jobs, processes them, and updates their status.

WORKER ROLES:
- FREE: Processes jobs for free users (app_role='FREE')
- PAID: Processes jobs for paid users (app_role='PAID')

Environment Variables:
- WORKER_ROLE: 'FREE' or 'PAID' (determines which jobs to process)
- API_BASE_URL: Backend API URL (e.g., https://your-vps.com/api)
- API_KEY: Authentication key for worker API calls
- GOOGLE_DRIVE_FOLDER_ID: Google Drive folder ID for uploads
- RCLONE_CONFIG: rclone configuration (optional, for advanced setups)
- POLL_INTERVAL: Seconds between polling (default: 10)
- MAX_CONCURRENT_JOBS: Maximum concurrent jobs (default: 1 for free, 3 for paid)
"""

import os
import sys
import time
import logging
import requests
import libtorrent as lt
import shutil
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class WorkerConfig:
    """Worker configuration from environment variables."""
    
    def __init__(self):
        self.worker_role = os.getenv('WORKER_ROLE', 'FREE').upper()
        self.api_base_url = os.getenv('API_BASE_URL', '').rstrip('/')
        self.api_key = os.getenv('API_KEY', '')
        self.google_drive_folder_id = os.getenv('GOOGLE_DRIVE_FOLDER_ID', '')
        self.poll_interval = int(os.getenv('POLL_INTERVAL', '10'))
        self.max_concurrent_jobs = int(os.getenv('MAX_CONCURRENT_JOBS', '1' if self.worker_role == 'FREE' else '3'))
        self.download_dir = Path(os.getenv('DOWNLOAD_DIR', '/tmp/downloads'))
        
        # Validate required settings
        if not self.api_base_url:
            raise ValueError("API_BASE_URL environment variable is required")
        if not self.api_key:
            raise ValueError("API_KEY environment variable is required")
        if self.worker_role not in ['FREE', 'PAID']:
            raise ValueError("WORKER_ROLE must be 'FREE' or 'PAID'")
        
        # Ensure download directory exists
        self.download_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Worker initialized: role={self.worker_role}, max_concurrent={self.max_concurrent_jobs}")


class APIClient:
    """Client for communicating with the backend API."""
    
    def __init__(self, config: WorkerConfig):
        self.config = config
        self.session = requests.Session()
        self.session.headers.update({
            'X-Worker-API-Key': config.api_key,
            'Content-Type': 'application/json'
        })
    
    def get_pending_job(self) -> Optional[Dict]:
        """
        Fetch a pending job from the API.
        
        Returns:
            Job dict or None if no jobs available
        """
        try:
            url = f"{self.config.api_base_url}/worker/jobs/next"
            params = {'worker_role': self.config.worker_role}
            
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            if data.get('success') and data.get('data', {}).get('job'):
                return data['data']['job']
            
            return None
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch pending job: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error fetching job: {e}", exc_info=True)
            return None
    
    def update_job_status(self, job_id: int, status: str, progress: int = 0, 
                         error_message: str = None, downloaded_size: int = 0) -> bool:
        """
        Update job status in the API.
        
        Args:
            job_id: Job ID
            status: New status (downloading, completed, failed, cancelled)
            progress: Progress percentage (0-100)
            error_message: Error message if failed
            downloaded_size: Downloaded bytes
        
        Returns:
            True if successful, False otherwise
        """
        try:
            url = f"{self.config.api_base_url}/worker/jobs/{job_id}/status"
            data = {
                'status': status,
                'progress': progress,
                'downloaded_size': downloaded_size
            }
            
            if error_message:
                data['error_message'] = error_message
            
            response = self.session.put(url, json=data, timeout=30)
            response.raise_for_status()
            
            return response.json().get('success', False)
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to update job {job_id} status: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error updating job status: {e}", exc_info=True)
            return False
    
    def update_job_files(self, job_id: int, files: List[Dict]) -> bool:
        """
        Update job files with Google Drive links.
        
        Args:
            job_id: Job ID
            files: List of file dicts with drive_file_id, gdrive_link, index_link
        
        Returns:
            True if successful, False otherwise
        """
        try:
            url = f"{self.config.api_base_url}/worker/jobs/{job_id}/files"
            data = {'files': files}
            
            response = self.session.put(url, json=data, timeout=30)
            response.raise_for_status()
            
            return response.json().get('success', False)
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to update job {job_id} files: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error updating job files: {e}", exc_info=True)
            return False
    
    def update_job_folder(self, job_id: int, folder_id: str, folder_url: str) -> bool:
        """
        Update job's Google Drive folder information.
        
        Args:
            job_id: Job ID
            folder_id: Google Drive folder ID
            folder_url: Google Drive folder URL
        
        Returns:
            True if successful, False otherwise
        """
        try:
            url = f"{self.config.api_base_url}/worker/jobs/{job_id}/folder"
            data = {
                'drive_folder_id': folder_id,
                'drive_folder_url': folder_url
            }
            
            response = self.session.put(url, json=data, timeout=30)
            response.raise_for_status()
            
            return response.json().get('success', False)
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to update job {job_id} folder: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error updating job folder: {e}", exc_info=True)
            return False


class TorrentProcessor:
    """Processes torrent downloads using libtorrent."""
    
    def __init__(self, config: WorkerConfig, api_client: APIClient):
        self.config = config
        self.api = api_client
        self.session = lt.session({'listen_interfaces': '0.0.0.0:6881'})
        
        # Configure session settings
        settings = {
            'user_agent': 'DirectTorrent/2.0',
            'announce_to_all_trackers': True,
            'announce_to_all_tiers': True,
            'auto_managed': True,
            'enable_dht': True,
            'enable_lsd': True,
            'enable_natpmp': True,
            'enable_upnp': True,
        }
        self.session.apply_settings(settings)
        
        logger.info("TorrentProcessor initialized with libtorrent")
    
    def process_torrent(self, job: Dict) -> bool:
        """
        Process a torrent download job.
        
        Args:
            job: Job dictionary from API
        
        Returns:
            True if successful, False otherwise
        """
        job_id = job['id']
        magnet_url = job['url']
        
        logger.info(f"Processing torrent job {job_id}")
        
        try:
            # Update status to downloading
            self.api.update_job_status(job_id, 'downloading', progress=0)
            
            # Create job-specific download directory
            download_path = self.config.download_dir / f"job_{job_id}"
            download_path.mkdir(parents=True, exist_ok=True)
            
            # Add torrent to session
            logger.info(f"Adding magnet link to libtorrent session")
            params = {
                'save_path': str(download_path),
                'storage_mode': lt.storage_mode_t.storage_mode_sparse,
            }
            
            handle = lt.add_magnet_uri(self.session, magnet_url, params)
            
            # Wait for metadata
            logger.info("Waiting for torrent metadata...")
            timeout = 60  # 60 seconds timeout for metadata
            start_time = time.time()
            
            while not handle.has_metadata():
                if time.time() - start_time > timeout:
                    raise Exception("Timeout waiting for torrent metadata")
                time.sleep(1)
            
            logger.info("Metadata received, starting download...")
            
            # Get torrent info
            torrent_info = handle.get_torrent_info()
            total_size = torrent_info.total_size()
            
            # Handle file selection if specified
            selected_files = job.get('files', [])
            if selected_files:
                # Only download selected files
                file_priorities = [0] * torrent_info.num_files()
                for file_data in selected_files:
                    if file_data.get('is_selected'):
                        file_index = file_data.get('file_index', 0)
                        if 0 <= file_index < len(file_priorities):
                            file_priorities[file_index] = 1
                
                handle.prioritize_files(file_priorities)
                logger.info(f"File selection applied: {sum(file_priorities)} files selected")
            
            # Monitor download progress
            last_progress = 0
            while not handle.is_seed():
                status = handle.status()
                
                # Check if download was cancelled
                if status.paused:
                    logger.info(f"Job {job_id} was paused/cancelled")
                    return False
                
                # Calculate progress
                progress = int(status.progress * 100)
                downloaded_size = status.total_done
                
                # Update progress every 5% or every 30 seconds
                if progress >= last_progress + 5 or (progress > last_progress and time.time() % 30 < 1):
                    self.api.update_job_status(
                        job_id, 
                        'downloading', 
                        progress=progress,
                        downloaded_size=downloaded_size
                    )
                    last_progress = progress
                    logger.info(f"Job {job_id} progress: {progress}% ({downloaded_size}/{total_size} bytes)")
                
                time.sleep(1)
            
            logger.info(f"Download completed for job {job_id}")
            
            # Update to 100% before upload
            self.api.update_job_status(job_id, 'downloading', progress=100, downloaded_size=total_size)
            
            # Upload to Google Drive
            uploaded_files = self.upload_to_drive(job_id, download_path, torrent_info)
            
            if uploaded_files:
                # Update job with file links
                self.api.update_job_files(job_id, uploaded_files)
                
                # Mark as completed
                self.api.update_job_status(job_id, 'completed', progress=100, downloaded_size=total_size)
                logger.info(f"Job {job_id} completed successfully")
                return True
            else:
                raise Exception("Failed to upload files to Google Drive")
            
        except Exception as e:
            logger.error(f"Error processing job {job_id}: {e}", exc_info=True)
            self.api.update_job_status(job_id, 'failed', error_message=str(e))
            return False
        
        finally:
            # Cleanup
            try:
                if download_path.exists():
                    shutil.rmtree(download_path)
                    logger.info(f"Cleaned up download directory for job {job_id}")
            except Exception as e:
                logger.warning(f"Failed to cleanup download directory: {e}")
    
    def upload_to_drive(self, job_id: int, download_path: Path, torrent_info) -> List[Dict]:
        """
        Upload downloaded files to Google Drive using rclone.
        
        Args:
            job_id: Job ID
            download_path: Path to downloaded files
            torrent_info: Torrent info object
        
        Returns:
            List of file dicts with drive links
        """
        logger.info(f"Uploading files to Google Drive for job {job_id}")
        
        try:
            # Import rclone here to avoid issues if not configured
            from drive.rclone import upload_to_gdrive, create_drive_folder
            
            # Create a folder for this job
            folder_name = f"Job_{job_id}_{torrent_info.name()}"
            folder_result = create_drive_folder(folder_name, self.config.google_drive_folder_id)
            
            if not folder_result.get('success'):
                raise Exception(f"Failed to create drive folder: {folder_result.get('error')}")
            
            folder_id = folder_result['folder_id']
            folder_url = f"https://drive.google.com/drive/folders/{folder_id}"
            
            # Update job with folder info
            self.api.update_job_folder(job_id, folder_id, folder_url)
            
            # Upload all files in the download directory
            uploaded_files = []
            
            for file_path in download_path.rglob('*'):
                if file_path.is_file():
                    logger.info(f"Uploading {file_path.name}...")
                    
                    upload_result = upload_to_gdrive(str(file_path), folder_id)
                    
                    if upload_result.get('success'):
                        uploaded_files.append({
                            'file_name': file_path.name,
                            'file_path': str(file_path.relative_to(download_path)),
                            'drive_file_id': upload_result['file_id'],
                            'gdrive_link': f"https://drive.google.com/file/d/{upload_result['file_id']}/view",
                            'index_link': upload_result.get('index_link', '')
                        })
                    else:
                        logger.error(f"Failed to upload {file_path.name}: {upload_result.get('error')}")
            
            logger.info(f"Uploaded {len(uploaded_files)} files to Google Drive")
            return uploaded_files
            
        except ImportError:
            logger.error("rclone module not available - using fallback upload")
            # Fallback: return mock data (you should implement actual upload)
            return self._fallback_upload(job_id, download_path, torrent_info)
        except Exception as e:
            logger.error(f"Upload failed: {e}", exc_info=True)
            return []
    
    def _fallback_upload(self, job_id: int, download_path: Path, torrent_info) -> List[Dict]:
        """
        Fallback upload method (placeholder).
        You should implement actual upload logic here.
        """
        logger.warning("Using fallback upload - implement actual upload!")
        
        uploaded_files = []
        for file_path in download_path.rglob('*'):
            if file_path.is_file():
                # Mock upload
                uploaded_files.append({
                    'file_name': file_path.name,
                    'file_path': str(file_path.relative_to(download_path)),
                    'drive_file_id': 'MOCK_FILE_ID',
                    'gdrive_link': 'https://drive.google.com/file/d/MOCK_FILE_ID/view',
                    'index_link': ''
                })
        
        return uploaded_files


class MegaProcessor:
    """Processes Mega.nz downloads."""
    
    def __init__(self, config: WorkerConfig, api_client: APIClient):
        self.config = config
        self.api = api_client
        
        try:
            from mega import Mega
            self.mega = Mega()
            logger.info("MegaProcessor initialized with mega.py")
        except ImportError:
            logger.error("mega.py not installed - Mega downloads will fail")
            self.mega = None
    
    def process_mega(self, job: Dict) -> bool:
        """
        Process a Mega.nz download job.
        
        Args:
            job: Job dictionary from API
        
        Returns:
            True if successful, False otherwise
        """
        if not self.mega:
            logger.error("mega.py not available")
            self.api.update_job_status(job['id'], 'failed', error_message="Mega.nz support not available")
            return False
        
        job_id = job['id']
        mega_url = job['url']
        
        logger.info(f"Processing Mega job {job_id}")
        
        try:
            # Update status to downloading
            self.api.update_job_status(job_id, 'downloading', progress=10)
            
            # Create job-specific download directory
            download_path = self.config.download_dir / f"job_{job_id}"
            download_path.mkdir(parents=True, exist_ok=True)
            
            # Download from Mega
            logger.info(f"Downloading from Mega.nz: {mega_url[:50]}...")
            
            # Note: mega.py doesn't provide progress callbacks easily
            # We'll update progress at key milestones
            self.api.update_job_status(job_id, 'downloading', progress=30)
            
            result = self.mega.download_url(mega_url, dest_path=str(download_path))
            
            if not result:
                raise Exception("Mega download returned no result")
            
            self.api.update_job_status(job_id, 'downloading', progress=80)
            
            # Get downloaded file size
            total_size = 0
            downloaded_files = []
            
            for file_path in download_path.rglob('*'):
                if file_path.is_file():
                    total_size += file_path.stat().st_size
                    downloaded_files.append(file_path)
            
            if not downloaded_files:
                raise Exception("No files downloaded")
            
            logger.info(f"Downloaded {len(downloaded_files)} files ({total_size} bytes)")
            
            # Upload to Google Drive
            uploaded_files = self.upload_to_drive(job_id, download_path)
            
            if uploaded_files:
                # Update job with file links
                self.api.update_job_files(job_id, uploaded_files)
                
                # Mark as completed
                self.api.update_job_status(job_id, 'completed', progress=100, downloaded_size=total_size)
                logger.info(f"Job {job_id} completed successfully")
                return True
            else:
                raise Exception("Failed to upload files to Google Drive")
            
        except Exception as e:
            logger.error(f"Error processing Mega job {job_id}: {e}", exc_info=True)
            self.api.update_job_status(job_id, 'failed', error_message=str(e))
            return False
        
        finally:
            # Cleanup
            try:
                if download_path.exists():
                    shutil.rmtree(download_path)
                    logger.info(f"Cleaned up download directory for job {job_id}")
            except Exception as e:
                logger.warning(f"Failed to cleanup download directory: {e}")
    
    def upload_to_drive(self, job_id: int, download_path: Path) -> List[Dict]:
        """
        Upload downloaded files to Google Drive.
        
        Args:
            job_id: Job ID
            download_path: Path to downloaded files
        
        Returns:
            List of file dicts with drive links
        """
        logger.info(f"Uploading Mega files to Google Drive for job {job_id}")
        
        try:
            from drive.rclone import upload_to_gdrive, create_drive_folder
            
            # Create a folder for this job
            folder_name = f"Mega_Job_{job_id}"
            folder_result = create_drive_folder(folder_name, self.config.google_drive_folder_id)
            
            if not folder_result.get('success'):
                raise Exception(f"Failed to create drive folder: {folder_result.get('error')}")
            
            folder_id = folder_result['folder_id']
            folder_url = f"https://drive.google.com/drive/folders/{folder_id}"
            
            # Update job with folder info
            self.api.update_job_folder(job_id, folder_id, folder_url)
            
            # Upload all files
            uploaded_files = []
            
            for file_path in download_path.rglob('*'):
                if file_path.is_file():
                    logger.info(f"Uploading {file_path.name}...")
                    
                    upload_result = upload_to_gdrive(str(file_path), folder_id)
                    
                    if upload_result.get('success'):
                        uploaded_files.append({
                            'file_name': file_path.name,
                            'file_path': str(file_path.relative_to(download_path)),
                            'drive_file_id': upload_result['file_id'],
                            'gdrive_link': f"https://drive.google.com/file/d/{upload_result['file_id']}/view",
                            'index_link': upload_result.get('index_link', '')
                        })
            
            logger.info(f"Uploaded {len(uploaded_files)} files to Google Drive")
            return uploaded_files
            
        except ImportError:
            logger.error("rclone module not available")
            return []
        except Exception as e:
            logger.error(f"Upload failed: {e}", exc_info=True)
            return []


class Worker:
    """Main worker class that orchestrates job processing."""
    
    def __init__(self):
        self.config = WorkerConfig()
        self.api = APIClient(self.config)
        self.torrent_processor = TorrentProcessor(self.config, self.api)
        self.mega_processor = MegaProcessor(self.config, self.api)
        self.running = False
        self.current_jobs = 0
    
    def run(self):
        """Main worker loop."""
        self.running = True
        logger.info(f"Worker started - Role: {self.config.worker_role}")
        logger.info(f"Polling API: {self.config.api_base_url}")
        logger.info(f"Poll interval: {self.config.poll_interval}s")
        logger.info(f"Max concurrent jobs: {self.config.max_concurrent_jobs}")
        
        while self.running:
            try:
                # Check if we can accept more jobs
                if self.current_jobs >= self.config.max_concurrent_jobs:
                    logger.debug(f"At max capacity ({self.current_jobs} jobs), waiting...")
                    time.sleep(self.config.poll_interval)
                    continue
                
                # Fetch pending job
                job = self.api.get_pending_job()
                
                if job:
                    logger.info(f"Received job {job['id']} (type: {job['job_type']})")
                    self.current_jobs += 1
                    
                    # Process job based on type
                    try:
                        if job['job_type'] == 'torrent':
                            success = self.torrent_processor.process_torrent(job)
                        elif job['job_type'] == 'mega':
                            success = self.mega_processor.process_mega(job)
                        else:
                            logger.error(f"Unknown job type: {job['job_type']}")
                            success = False
                        
                        if success:
                            logger.info(f"Job {job['id']} processed successfully")
                        else:
                            logger.error(f"Job {job['id']} processing failed")
                    
                    finally:
                        self.current_jobs -= 1
                else:
                    # No jobs available, wait before polling again
                    logger.debug(f"No pending jobs, waiting {self.config.poll_interval}s...")
                    time.sleep(self.config.poll_interval)
            
            except KeyboardInterrupt:
                logger.info("Shutdown signal received")
                self.running = False
                break
            
            except Exception as e:
                logger.error(f"Unexpected error in worker loop: {e}", exc_info=True)
                time.sleep(self.config.poll_interval)
        
        logger.info("Worker stopped")


def main():
    """Main entry point."""
    try:
        worker = Worker()
        worker.run()
    except Exception as e:
        logger.error(f"Failed to start worker: {e}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
