import os
import sys
import json
import shutil
import subprocess
import datetime
import redis
from pathlib import Path
from dotenv import load_dotenv
from google.cloud import storage

from analysis_services.src.workers.main import organize_video_locally

# ==============================================================================
#  1. SETUP: CONFIGURE PATHS AND ENVIRONMENT
# ==============================================================================

current_dir = Path(__file__).resolve()
project_root = current_dir.parent.parent.parent
dotenv_path = project_root / '.env'
print(f"[*] Loading environment variables from: {dotenv_path}")
load_dotenv(dotenv_path=dotenv_path)

# --- Define Constants ---
OUTPUT_ROOT_DIR = project_root / "categorized_videos"
OUTPUT_ROOT_DIR.mkdir(exist_ok=True)
GCS_BUCKET_NAME = os.getenv("GCS_BUCKET_NAME")


REDIS_URL = os.getenv("REDIS_URL")
if not REDIS_URL:
    raise ValueError("REDIS_URL environment variable not set or .env file not found.")
r = redis.from_url(REDIS_URL, decode_responses=True)
print("[+] Successfully configured Redis client.")

# ==============================================================================
#  2. HELPER FUNCTIONS (Simplified)
# ==============================================================================

# def organize_video_locally(video_path: Path, enriched_data: dict):
#     """Creates a directory structure based on the detected action."""
#     action = enriched_data.get('action')
#     if not action or action.lower() == 'none':
#         print(f"[*] Action is '{action}'. Skipping local file organization.")
#         return
#     if not video_path.is_file():
#         print(f"❌ ERROR: Source video file not found at {video_path}")
#         return

#     keys_to_use = ["motion", "camera_movement", "lighting", "scenery"]
#     action_dir = OUTPUT_ROOT_DIR / action
#     action_dir.mkdir(exist_ok=True)
#     shutil.copy(video_path, action_dir)
#     print(f"[*] Copied video to main action folder: {action_dir}")
#     for key in keys_to_use:
#         value = enriched_data.get(key)
#         if value:
#             safe_value_name = str(value).strip().replace(" ", "_")
#             category_folder = action_dir / f"{key}_{safe_value_name}"
#             category_folder.mkdir(exist_ok=True)
#             shutil.copy(video_path, category_folder)
#             print(f"[*] Copied video to category folder: {category_folder}")

# ==============================================================================
#  3. MAIN EXECUTION BLOCK
# ==============================================================================

if __name__ == "__main__":
    # --- Check for Command-Line Arguments ---
    if len(sys.argv) < 2:
        print("\nUsage: python scripts/test_local_processing.py <path_to_local_video> [--no-cleanup]")
        print("Example: python scripts/test_local_processing.py temp_downloads/my_test_video.mp4")
        print("  --no-cleanup: Optional flag to prevent deletion of organized folders for inspection.")
        sys.exit(1)

    # Convert the input argument to a Path object
    local_video_path_arg = Path(sys.argv[1])
    # Make sure the path is absolute or relative to the monorepo root
    local_video_path = project_root / local_video_path_arg

    if not local_video_path.is_file():
        print(f"❌ ERROR: Input video file not found at the specified path: {local_video_path}")
        sys.exit(1)

    no_cleanup = "--no-cleanup" in sys.argv
    
    # --- MOCK AI RESULTS (No API calls will be made) ---
    print("\n--- Using Mock AI Results ---")
    mock_enriched_data = {
      "action": "running",
      "scenery": "beach",
      "camera_movement": "moving",
      "motion": "high",
      "lighting": "bright",
      # Other data is not used by the organization function, but good to have for context
      "labels": ["person", "running", "sand", "ocean", "waves"],
    }
    mock_final_summary = "beach_run"
    print(json.dumps(mock_enriched_data, indent=2))
    print(f"Mock Final Summary: '{mock_final_summary}'")
    print("---------------------------\n")

    action_dir_path = None
    local_zip_path = None

    # Helper function to make publishing cleaner
    # def publish_status(message):
    #     print(message) # Also print to the worker's console for debugging
    #     r.publish(status_channel, message)


    try:
        # 1. Organize the local file (using the path from the command line)
        organize_video_locally(local_video_path, mock_enriched_data, mock_final_summary)
        
    # ======CMD:GENERATE AND PUBLISH THE DIRECTORY TREE ===
        summary_dir_path = OUTPUT_ROOT_DIR 
        print(f"[*] Generating directory tree for: {summary_dir_path}")
        try:
            result = subprocess.run(['tree', str(summary_dir_path)], capture_output=True, text=True, check=True)
            tree_output = result.stdout
        except (subprocess.CalledProcessError, FileNotFoundError):
            print("[WORKER] 'tree' command not found or failed. Falling back to recursive listing.")
            try:
                # 'ls -R' lists files recursively, which is a good alternative
                result_ls = subprocess.run(
                    ['ls', '-R', str(action_dir_path)],
                    capture_output=True,
                    text=True,
                    check=True
                )
                tree_output = f"Directory listing for '{action_dir_path.name}':\n\n"
                tree_output += result_ls.stdout
            except Exception as ls_error:
                # 3. If 'ls' also fails (which is very unlikely), provide a final error message
                tree_output = f"Could not generate directory listing. Both 'tree' and 'ls' failed.\nError: {ls_error}"

            print("\n--- FINAL DIRECTORY STRUCTURE ---")
            for line in tree_output.splitlines():
                print(line)
            print("---------------------------------")
            
            print("✅ Full processing complete.")


            
            # 2. Organize the file in Google Cloud Storage
            print(f"[WORKER] Organizing file in cloud storage using summary...")
            storage_client = storage.Client()
            bucket = storage_client.bucket(OUTPUT_BUCKET_NAME)
            source_blob = bucket.blob(original_filename)

            # Create the new "folder" structure

            labels_str = "_".join(categories["labels"][:3])  # Use top 3 labels

            destination_path = (
                f"{labels_str}/"
                f"{original_filename}"
            )
            
            
            # Copy the blob to the new path and delete the old one
            bucket.copy_blob(source_blob, bucket, new_name=destination_path)
            source_blob.delete()
            
            # print(f"✅ Video moved to: gs://{OUTPUT_BUCKET_NAME}/{destination_path}")
            print(f"✅ Video moved successfully.")
            print("✅ Full processing complete.")



    except Exception as e:
        print(f"❌ Error processing : {e}")
        error_message = f"❌ An unhandled error occurred: {e}"
        print(error_message)
    finally:

        if local_video_path and local_video_path.exists():
            print(f"[WORKER] Cleaning up temporary file: {local_video_path}")
            local_video_path.unlink()
        # ALWAYS publish a "DONE" message to tell the frontend to close the connection.
        print("DONE")