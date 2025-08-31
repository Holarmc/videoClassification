import sys
import os
import json
import redis
from dotenv import load_dotenv
from pathlib import Path
from urllib.parse import urlparse

def main():
    """
    Manually pushes a job to the Redis queue for a video already in GCS.
    """
    # --- 1. Load Environment Variables ---
    # This logic should be identical to your worker's .env loading
    current_file_path = Path(__file__).resolve()
    project_root = current_file_path.parent.parent.parent
    dotenv_path = project_root / '.env'
    load_dotenv(dotenv_path=dotenv_path)
    
    REDIS_URL = os.getenv("REDIS_URL")
    if not REDIS_URL:
        print("❌ ERROR: REDIS_URL environment variable not set or .env file not found.")
        sys.exit(1)

    # --- 2. Check for Command-Line Argument ---
    if len(sys.argv) < 2:
        print("Usage: python scripts/rerun_job.py <gcs_uri>")
        print("Example: python scripts/rerun_job.py gs://your-bucket/your-video.mp4")
        sys.exit(1)

    gcs_uri = sys.argv[1]
    
    # --- 3. Construct the Job Payload ---
    # The worker needs both the URI and the plain filename
    try:
        # A simple way to get the filename from the GCS URI
        filename = os.path.basename(urlparse(gcs_uri).path)
        if not filename:
            raise ValueError("Could not parse filename from GCS URI")
    except Exception as e:
        print(f"❌ ERROR: Invalid GCS URI format. {e}")
        sys.exit(1)

    job = {
        "jobId": f"manual-rerun-{os.urandom(4).hex()}", # Create a random ID
        "gcsUri": gcs_uri,
        "filename": filename,
    }
    
    # --- 4. Connect to Redis and Push the Job ---
    try:
        print(f"[*] Connecting to Redis...")
        r = redis.from_url(REDIS_URL)
        
        job_json = json.dumps(job)
        r.lpush('video-jobs', job_json)
        
        print("\n✅ Job successfully queued for processing!")
        print("-----------------------------------------")
        print(f"  GCS URI: {job['gcsUri']}")
        print(f"  Job ID:  {job['jobId']}")
        print("-----------------------------------------")
        print("Watch your Python worker's terminal for processing logs.")
        
    except redis.exceptions.RedisError as e:
        print(f"❌ ERROR: Could not connect to or push to Redis: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()