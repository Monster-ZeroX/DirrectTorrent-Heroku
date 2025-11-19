"""
Google Drive Upload Module using rclone

This module provides functions to upload files to Google Drive using rclone.
rclone must be installed and configured on the Heroku dyno.
"""

import os
import subprocess
import logging
from pathlib import Path
from typing import Dict, Optional

logger = logging.getLogger(__name__)


def check_rclone_installed() -> bool:
    """Check if rclone is installed and available."""
    try:
        result = subprocess.run(['rclone', 'version'], capture_output=True, text=True, timeout=10)
        return result.returncode == 0
    except Exception:
        return False


def create_drive_folder(folder_name: str, parent_folder_id: Optional[str] = None) -> Dict:
    """
    Create a folder in Google Drive.
    
    Args:
        folder_name: Name of the folder to create
        parent_folder_id: Parent folder ID (optional)
    
    Returns:
        dict: {'success': True/False, 'folder_id': '...', 'error': '...'}
    """
    try:
        if not check_rclone_installed():
            return {
                'success': False,
                'error': 'rclone not installed'
            }
        
        # Build rclone command to create folder
        remote_path = f"gdrive:{folder_name}"
        if parent_folder_id:
            remote_path = f"gdrive:{{{parent_folder_id}}}/{folder_name}"
        
        # Create folder using rclone mkdir
        cmd = ['rclone', 'mkdir', remote_path]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        
        if result.returncode != 0:
            logger.error(f"rclone mkdir failed: {result.stderr}")
            return {
                'success': False,
                'error': result.stderr
            }
        
        # Get folder ID using rclone lsjson
        cmd_lsjson = ['rclone', 'lsjson', remote_path]
        result_lsjson = subprocess.run(cmd_lsjson, capture_output=True, text=True, timeout=30)
        
        if result_lsjson.returncode == 0:
            import json
            folder_info = json.loads(result_lsjson.stdout)
            if folder_info and len(folder_info) > 0:
                folder_id = folder_info[0].get('ID', 'unknown')
            else:
                folder_id = 'unknown'
        else:
            folder_id = 'unknown'
        
        logger.info(f"Created folder: {folder_name} (ID: {folder_id})")
        
        return {
            'success': True,
            'folder_id': folder_id,
            'folder_name': folder_name
        }
        
    except Exception as e:
        logger.error(f"Failed to create folder: {e}", exc_info=True)
        return {
            'success': False,
            'error': str(e)
        }


def upload_to_gdrive(file_path: str, folder_id: Optional[str] = None) -> Dict:
    """
    Upload a file to Google Drive using rclone.
    
    Args:
        file_path: Path to the file to upload
        folder_id: Google Drive folder ID to upload to (optional)
    
    Returns:
        dict: {
            'success': True/False,
            'file_id': '...',
            'file_name': '...',
            'index_link': '...',  # If index server is configured
            'error': '...'
        }
    """
    try:
        if not check_rclone_installed():
            return {
                'success': False,
                'error': 'rclone not installed'
            }
        
        file_path_obj = Path(file_path)
        
        if not file_path_obj.exists():
            return {
                'success': False,
                'error': f'File not found: {file_path}'
            }
        
        # Build remote path
        if folder_id:
            remote_path = f"gdrive:{{{folder_id}}}"
        else:
            remote_path = "gdrive:"
        
        # Upload file using rclone copy
        cmd = [
            'rclone',
            'copy',
            str(file_path),
            remote_path,
            '--verbose',
            '--progress'
        ]
        
        logger.info(f"Uploading {file_path_obj.name} to Google Drive...")
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)  # 1 hour timeout
        
        if result.returncode != 0:
            logger.error(f"rclone upload failed: {result.stderr}")
            return {
                'success': False,
                'error': result.stderr
            }
        
        # Get file ID using rclone lsjson
        cmd_lsjson = ['rclone', 'lsjson', f"{remote_path}/{file_path_obj.name}"]
        result_lsjson = subprocess.run(cmd_lsjson, capture_output=True, text=True, timeout=30)
        
        file_id = 'unknown'
        if result_lsjson.returncode == 0:
            import json
            try:
                files = json.loads(result_lsjson.stdout)
                if files and len(files) > 0:
                    file_id = files[0].get('ID', 'unknown')
            except json.JSONDecodeError:
                logger.warning("Failed to parse lsjson output")
        
        logger.info(f"Uploaded {file_path_obj.name} successfully (ID: {file_id})")
        
        # Generate index link if INDEX_URL is set
        index_link = ''
        index_url = os.getenv('INDEX_URL', '')
        if index_url and file_id != 'unknown':
            index_link = f"{index_url.rstrip('/')}/{file_path_obj.name}"
        
        return {
            'success': True,
            'file_id': file_id,
            'file_name': file_path_obj.name,
            'index_link': index_link
        }
        
    except subprocess.TimeoutExpired:
        logger.error(f"Upload timeout for {file_path}")
        return {
            'success': False,
            'error': 'Upload timeout'
        }
    except Exception as e:
        logger.error(f"Upload failed: {e}", exc_info=True)
        return {
            'success': False,
            'error': str(e)
        }


def setup_rclone_config(service_account_json: str = None) -> bool:
    """
    Set up rclone configuration for Google Drive.
    
    Args:
        service_account_json: Path to service account JSON file (optional)
    
    Returns:
        True if successful, False otherwise
    """
    try:
        # This is a placeholder - actual implementation would depend on
        # how you want to configure rclone (service account, OAuth, etc.)
        
        # For Heroku deployment, you would typically:
        # 1. Set RCLONE_CONFIG environment variable to a base64-encoded config
        # 2. Decode and write it to /app/rclone.conf
        # 3. Set environment variable for rclone to use it
        
        rclone_config_b64 = os.getenv('RCLONE_CONFIG_BASE64')
        if rclone_config_b64:
            import base64
            config_content = base64.b64decode(rclone_config_b64).decode('utf-8')
            
            config_path = Path('/app/rclone.conf')
            config_path.write_text(config_content)
            
            os.environ['RCLONE_CONFIG'] = str(config_path)
            logger.info("rclone configuration set up successfully")
            return True
        
        # Check if config already exists
        if os.getenv('RCLONE_CONFIG'):
            logger.info(f"Using existing rclone config: {os.getenv('RCLONE_CONFIG')}")
            return True
        
        logger.warning("No rclone configuration found")
        return False
        
    except Exception as e:
        logger.error(f"Failed to setup rclone config: {e}", exc_info=True)
        return False
