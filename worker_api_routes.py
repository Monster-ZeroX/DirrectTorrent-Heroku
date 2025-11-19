"""
Worker API Routes

These routes are called by the Heroku worker apps to:
1. Fetch pending jobs for their role (FREE or PAID)
2. Update job status and progress
3. Update job files with Google Drive links

These routes are protected by API key authentication (X-Worker-API-Key header).
"""

from flask import Blueprint, request, jsonify
from webapp.app import db
from webapp.models import Job, JobFile
from datetime import datetime
from functools import wraps
import os

worker_bp = Blueprint('worker', __name__)


def require_worker_api_key(f):
    """
    Decorator to require worker API key authentication.
    
    The API key is checked against the WORKER_API_KEY environment variable.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        api_key = request.headers.get('X-Worker-API-Key')
        expected_key = os.getenv('WORKER_API_KEY', '')
        
        if not expected_key:
            return jsonify({
                'success': False,
                'error': 'Worker API not configured'
            }), 500
        
        if not api_key or api_key != expected_key:
            return jsonify({
                'success': False,
                'error': 'Invalid or missing API key'
            }), 401
        
        return f(*args, **kwargs)
    
    return decorated_function


@worker_bp.route('/jobs/next', methods=['GET'])
@require_worker_api_key
def get_next_job():
    """
    Get the next pending job for the worker's role.
    
    Query params:
        worker_role: 'FREE' or 'PAID' (determines which jobs to fetch)
    
    Returns:
        200: {success: True, data: {job: {...}}} or {success: True, data: {job: null}}
        400: {success: False, error: "..."}
    """
    try:
        worker_role = request.args.get('worker_role', '').upper()
        
        if worker_role not in ['FREE', 'PAID']:
            return jsonify({
                'success': False,
                'error': 'Invalid worker_role. Must be FREE or PAID'
            }), 400
        
        # Find the oldest pending job for this worker role
        job = Job.query.filter_by(
            status='pending',
            app_role=worker_role
        ).order_by(Job.created_at.asc()).first()
        
        if not job:
            return jsonify({
                'success': True,
                'data': {
                    'job': None
                }
            }), 200
        
        # Return job data
        return jsonify({
            'success': True,
            'data': {
                'job': job.to_dict()
            }
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@worker_bp.route('/jobs/<int:job_id>/status', methods=['PUT'])
@require_worker_api_key
def update_job_status(job_id):
    """
    Update a job's status and progress.
    
    Request JSON:
        {
            "status": "downloading|completed|failed|cancelled",
            "progress": 0-100,
            "downloaded_size": 123456789,  // optional
            "error_message": "..."  // optional, for failed jobs
        }
    
    Returns:
        200: {success: True, data: {job: {...}}}
        404: {success: False, error: "Job not found"}
    """
    try:
        job = Job.query.get(job_id)
        
        if not job:
            return jsonify({
                'success': False,
                'error': 'Job not found'
            }), 404
        
        data = request.get_json()
        
        # Update job fields
        if 'status' in data:
            job.status = data['status']
        
        if 'progress' in data:
            job.progress = data['progress']
        
        if 'downloaded_size' in data:
            job.downloaded_size = data['downloaded_size']
        
        if 'error_message' in data:
            job.error_message = data['error_message']
        
        # Set completed_at timestamp if status is completed
        if job.status == 'completed' and not job.completed_at:
            job.completed_at = datetime.utcnow()
        
        job.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'data': {
                'job': job.to_dict()
            }
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@worker_bp.route('/jobs/<int:job_id>/files', methods=['PUT'])
@require_worker_api_key
def update_job_files(job_id):
    """
    Update job files with Google Drive links.
    
    Request JSON:
        {
            "files": [
                {
                    "file_name": "video.mp4",
                    "file_path": "folder/video.mp4",
                    "drive_file_id": "1ABC...",
                    "gdrive_link": "https://drive.google.com/file/d/1ABC.../view",
                    "index_link": "https://index.example.com/video.mp4"
                },
                ...
            ]
        }
    
    Returns:
        200: {success: True, data: {files_updated: 5}}
        404: {success: False, error: "Job not found"}
    """
    try:
        job = Job.query.get(job_id)
        
        if not job:
            return jsonify({
                'success': False,
                'error': 'Job not found'
            }), 404
        
        data = request.get_json()
        files_data = data.get('files', [])
        
        files_updated = 0
        
        for file_data in files_data:
            file_name = file_data.get('file_name')
            
            # Find existing job file by name
            job_file = JobFile.query.filter_by(
                job_id=job_id,
                file_name=file_name
            ).first()
            
            if job_file:
                # Update existing file
                job_file.drive_file_id = file_data.get('drive_file_id')
                job_file.gdrive_link = file_data.get('gdrive_link')
                job_file.index_link = file_data.get('index_link')
            else:
                # Create new file entry
                job_file = JobFile(
                    job_id=job_id,
                    file_name=file_name,
                    file_path=file_data.get('file_path', file_name),
                    file_size=file_data.get('file_size', 0),
                    drive_file_id=file_data.get('drive_file_id'),
                    gdrive_link=file_data.get('gdrive_link'),
                    index_link=file_data.get('index_link'),
                    is_selected=True
                )
                db.session.add(job_file)
            
            files_updated += 1
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'data': {
                'files_updated': files_updated
            }
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@worker_bp.route('/jobs/<int:job_id>/folder', methods=['PUT'])
@require_worker_api_key
def update_job_folder(job_id):
    """
    Update job's Google Drive folder information.
    
    Request JSON:
        {
            "drive_folder_id": "1XYZ...",
            "drive_folder_url": "https://drive.google.com/drive/folders/1XYZ..."
        }
    
    Returns:
        200: {success: True, data: {job: {...}}}
        404: {success: False, error: "Job not found"}
    """
    try:
        job = Job.query.get(job_id)
        
        if not job:
            return jsonify({
                'success': False,
                'error': 'Job not found'
            }), 404
        
        data = request.get_json()
        
        if 'drive_folder_id' in data:
            job.drive_folder_id = data['drive_folder_id']
        
        if 'drive_folder_url' in data:
            job.drive_folder_url = data['drive_folder_url']
        
        job.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'data': {
                'job': job.to_dict()
            }
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@worker_bp.route('/health', methods=['GET'])
def worker_health():
    """
    Health check endpoint for workers.
    
    Returns:
        200: {success: True, message: "Worker API is healthy"}
    """
    return jsonify({
        'success': True,
        'message': 'Worker API is healthy'
    }), 200
