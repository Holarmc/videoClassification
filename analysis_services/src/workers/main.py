import os
import sys
import redis
import json
import subprocess
from dotenv import load_dotenv
from pathlib import Path
import shutil
import datetime
from google.cloud import videointelligence_v1 as videointelligence
from google.cloud import storage


# === DYNAMIC PATH MODIFICATION TO FIND THE CREWAI PROJECT ===
current_file_path = Path(__file__).resolve()
analysis_service_root = current_file_path.parent.parent.parent
project_root = analysis_service_root.parent
crewai_services_src_path = project_root / 'crewai_services' / 'src'

#output direcory for pocessed videos folders and zipped videos
OUTPUT_ROOT_DIR = project_root / "processed_videos"
OUTPUT_ROOT_DIR.mkdir(exist_ok=True)

#output direcory for pocessed videos and categorization
CATEGORIZED_VIDEO_DIR = OUTPUT_ROOT_DIR / "categorized_videos"
CATEGORIZED_VIDEO_DIR.mkdir(exist_ok=True)


# 5. Add the CrewAI source path to the Python import path
if str(crewai_services_src_path) not in sys.path:
    sys.path.insert(0, str(crewai_services_src_path))
    print(f"[*] Added CrewAI source path to system path: {crewai_services_src_path}")

# import directly from the other project
from video_scene_interpretation_automation_system.task_executor import execute_crew_with_video_data

# updating .env path
dotenv_path = project_root / '.env'

print(f"[*] Attempting to load .env file from: {dotenv_path}")

# Check if the file actually exists before trying to load it
if not dotenv_path.is_file():
    print(f"[!] WARNING: .env file not found at the expected path.")
    
load_dotenv(dotenv_path=dotenv_path)



# --- GCP Configuration ---
# The client libraries will automatically use GOOGLE_APPLICATION_CREDENTIALS and GOOGLE_CLOUD_PROJECT
OUTPUT_BUCKET_NAME = os.getenv("GCS_BUCKET_NAME", "processsed_videos")
print("[+] Successfully configured Google Cloud clients.")

# --- Redis Connection ---
REDIS_URL = os.getenv("REDIS_URL")
if not REDIS_URL:
    raise ValueError("REDIS_URL environment variable not set or .env file not found.")
r = redis.from_url(REDIS_URL, decode_responses=True)
print("[+] Successfully configured Redis client.")




def parse_analysis_results(results) -> dict:
    """Parses video analysis results. Returns raw labels + inferred motion/movement."""

    annotation = results.annotation_results[0]
    labels = annotation.segment_label_annotations
    object_annotations = annotation.object_annotations
    shot_annotations = annotation.shot_annotations

    # --- 1. Collect model-predicted labels (no filtering) ---
    all_labels = [label.entity.description.lower() for label in labels]

    # --- 2. Infer motion level from object tracking + shot detection ---
    num_objects = len(object_annotations)
    num_shots = len(shot_annotations)
    motion_scores = []

    for obj in object_annotations:
        frames = obj.frames
        motion_total = 0
        for i in range(1, len(frames)):
            prev = frames[i - 1].normalized_bounding_box
            curr = frames[i].normalized_bounding_box
            dx = abs(curr.left - prev.left)
            dy = abs(curr.top - prev.top)
            movement = (dx**2 + dy**2)**0.5
            motion_total += movement
        if frames:
            avg_motion = motion_total / len(frames)
            motion_scores.append(avg_motion)

    avg_motion_score = sum(motion_scores) / len(motion_scores) if motion_scores else 0

    # Motion level
    if avg_motion_score > 0.03 or num_objects > 20 or num_shots > 20:
        motion = "high"
    elif avg_motion_score > 0.01 or num_objects > 8 or num_shots > 8:
        motion = "medium"
    else:
        motion = "low"

    # Camera movement proxy
    camera_movement = "moving" if avg_motion_score > 0.02 else "static"

    # Lighting (basic heuristic)
    lighting = "normal"
    if any("night" in l for l in all_labels):
        lighting = "dark"
    elif any(l in ["sunlight", "day", "bright"] for l in all_labels):
        lighting = "bright"

    return {
        "labels": all_labels,               # raw model predictions
        "motion": motion,                   # inferred from tracking + cuts
        "camera_movement": camera_movement, # inferred from motion delta
        "lighting": lighting,               # weak inference
        "object_count": num_objects,        # helpful for tuning
        "shot_count": num_shots,            # useful for debugging
        "avg_motion_score": avg_motion_score, # expose for calibration
    }


def analyze_video(gcs_uri: str) -> dict:
    """Calls the Video Intelligence API and returns the parsed results."""

    video_client = videointelligence.VideoIntelligenceServiceClient()

    features = [
        videointelligence.Feature.LABEL_DETECTION,
        videointelligence.Feature.SHOT_CHANGE_DETECTION,
        videointelligence.Feature.OBJECT_TRACKING,
    ]

    request = videointelligence.AnnotateVideoRequest(
        input_uri=gcs_uri,
        features=features,
    )

    print(f"[*] Submitting video for analysis: {gcs_uri}")
    operation = video_client.annotate_video(request=request)

    print("[*] Waiting for analysis to complete...")
    results = operation.result(timeout=300)
    print("[+] Analysis complete.")

    return parse_analysis_results(results)


# === NHELPER FUNCTION FOR FILE ORGANIZATION ===
def organize_video_locally(video_path: Path, enriched_data: dict, final_summary: str):
    """
    Creates a directory structure based on analysis and copies the video into it.
    
    Args:
        video_path: The Path object to the source video file.
        enriched_data: The dictionary output from the first agent.
        final_summary: The string output from the second agent.
    """
    if not video_path.is_file():
        print(f"❌ ERROR: Source video file not found at {video_path}")
        return

    # Define which keys from the analysis we want to use for folder creation
    keys_to_use = ["action","motion", "camera_movement", "lighting", "scenery"]
    
    # 1. Create the main output directory for this specific video, named after the final summary
    summary_dir = CATEGORIZED_VIDEO_DIR / final_summary
    summary_dir.mkdir(exist_ok=True)
    
    # Copy the video into the main summary folder
    shutil.copy(video_path, summary_dir)
    print(f"[*] Copied video to main summary folder: {summary_dir}")

    # 2. Create subfolders for each specified key and copy the video there
    for key in keys_to_use:
        value = enriched_data.get(key)
        if value and value != "none":
            # Sanitize the value to make it a valid folder name (e.g., remove spaces)
            safe_value_name = str(value).strip().replace(" ", "_")
            
            # Create the categorical folder path
            category_folder = CATEGORIZED_VIDEO_DIR / f"{key}"
            category_folder.mkdir(exist_ok=True)

            category_subfolder = category_folder / safe_value_name
            category_subfolder.mkdir(exist_ok=True)
            
            # Copy the video into the categorical folder
            shutil.copy(video_path, category_subfolder)
            print(f"[*] Copied video to category folder: {category_subfolder}")
    return CATEGORIZED_VIDEO_DIR
        

### DOwnload video from GCS to local directory
def download_blob(gcs_uri: str, destination_folder: Path) -> Path | None:
    """
    Downloads a blob from a GCS URI to a local destination folder.

    Args:
        gcs_uri: The full GCS URI (e.g., "gs://bucket-name/blob-name.mp4").
        destination_folder: The local directory (Path object) to download the file into.

    Returns:
        The local Path object to the downloaded file, or None if download fails.
    """
    try:
        # GCS URIs are in the format "gs://<bucket>/<blob>"
        bucket_name = gcs_uri.split('/')[2]
        blob_name = '/'.join(gcs_uri.split('/')[3:])
        
        storage_client = storage.Client()
        bucket = storage_client.bucket(bucket_name)
        blob = bucket.blob(blob_name)
        
        # Ensure the local destination folder exists
        destination_folder.mkdir(parents=True, exist_ok=True)
        local_file_path = destination_folder / os.path.basename(blob_name)

        print(f"[*] Downloading gs://{bucket_name}/{blob_name} to {local_file_path}...")
        blob.download_to_filename(str(local_file_path))
        print(f"✅ Download complete.")
        
        return local_file_path
    except Exception as e:
        print(f"❌ ERROR: Failed to download file from GCS. {e}")
        return None




#============================================================================
#  3. MAIN WORKER LOOP
# ==============================================================================

def main():
    """The main worker loop."""
    print("Worker started. Waiting for jobs on queue 'video-jobs'...")

    # Create a temporary directory for downloads
    temp_download_dir = project_root / "temp_downloads"
    while True:
        # Wait for a job
        _, job_data = r.brpop('video-jobs')
        job = json.loads(job_data)
        gcs_uri = job['gcsUri']
        # original_filename = job['filename']
        job_id = job.get('jobId', 'unknown-job') # Use .get for safety
        status_channel = f"status:{job_id}"

        # Helper function to make publishing cleaner
        def publish_status(message):
            print(message) # Also print to the worker's console for debugging
            r.publish(status_channel, message)

        print("\n" + "="*60)
        print(f"[*] Received new job ({job_id}). Processing: {gcs_uri}")
        print("="*60)

        local_video_path = None # Initialize to ensure it exists for the finally block


        try:
            # === STARTING PUBLISHING STATUSES===
            publish_status("[WORKER] Starting Video analysis...")
            publish_status("[*] Communicating with Model API...")
            
            # 1. Analyze the video
            categories = analyze_video(gcs_uri)
            if categories is None:
                publish_status("[WORKER] ❌ Model API analysis failed. Aborting.")
                continue

            publish_status("[WORKER] ✅ Model API analysis complete.")
            
            print(f"[*] Categories found: {categories}")
            publish_status(f"[WORKER] Categories found: {categories}")

            # Step 2: Run the CrewAI task with the results
            publish_status("[WORKER] Communicating with Model API...")
            publish_status("[*] Processing categories found...")
            publish_status("[*] thinking...")
            enriched_data, final_summary = execute_crew_with_video_data(categories)

            # print(f"[*] CrewAI Final Summary received: '{crewai_final_summary}'")
            # publish_status(f"[WORKER] ✅ CrewAI task complete. Final Summary: '{crewai_final_summary}'")
            publish_status(f"[WORKER] Action and scenery observations: {json.dumps(enriched_data)}")
            publish_status("[*] Attempting video categorization...")
            publish_status("[*] thinking...")
            publish_status(f"[WORKER] Video categorization: '{final_summary}'")

            ##===== Download the processed video locally ======
            publish_status("[WORKER] Downloading video from cloud storage...")
            local_video_path = download_blob(gcs_uri, temp_download_dir)
            if local_video_path is None:
                publish_status("❌ Download failed. Aborting job.")
                continue


             # ===  ORGANIZE THE LOCAL FILE ===
            publish_status("[WORKER] Organizing local file based on analysis...")
            organized_dir_path = organize_video_locally(local_video_path, enriched_data, final_summary)


            if organized_dir_path:
                # ======CMD:GENERATE AND PUBLISH THE DIRECTORY TREE ===
                # summary_dir_root = OUTPUT_ROOT_DIR 
                publish_status(f"[*] Generating directory tree for: {OUTPUT_ROOT_DIR}")
                try:
                    result = subprocess.run(['tree', str(OUTPUT_ROOT_DIR)], capture_output=True, text=True, check=True)
                    tree_output = result.stdout
                except (subprocess.CalledProcessError, FileNotFoundError):
                    publish_status("[WORKER] 'tree' command not found or failed. Falling back to recursive listing.")
                    try:
                        # 'ls -R' lists files recursively, which is a good alternative
                        result_ls = subprocess.run(
                            ['ls', '-R', str(OUTPUT_ROOT_DIR)],
                            capture_output=True,
                            text=True,
                            check=True
                        )
                        tree_output = f"Directory listing for: '{OUTPUT_ROOT_DIR}':\n\n {result_ls.stdout}"
                    except Exception as ls_error:
                        # 3. If 'ls' also fails (which is very unlikely), provide a final error message
                        tree_output = f"Could not generate directory listing. Both 'tree' and 'ls' failed.\nError: {ls_error}"
                
                # -- Creating a JSON object t wrap the multi-line tree output
                tree_message = {
                    "type": "TREE_DIAGRAM",
                    "payload": tree_output	
                }
                # -- Convert the object to a JSON string and publish it as a SINGLE message
                publish_status(json.dumps(tree_message))

                # publish_status("\n--- FINAL DIRECTORY STRUCTURE ---")
                # for line in tree_output.splitlines():
                #     publish_status(line)
                # publish_status("---------------------------------")
            else:
                print(f"Action value isn't provided")
                publish_status("[Model]--No action detected")

             # --- Create and Deliver Zip File ---
            publish_status(f"[*] Creating zip archive for {organized_dir_path}...")
            zip_filename_base = f"{final_summary}_{job_id}"
            local_zip_path_str = shutil.make_archive(str(OUTPUT_ROOT_DIR / zip_filename_base), 'zip', organized_dir_path)
            local_zip_path = Path(local_zip_path_str)
            publish_status(f"✅ Zip archive created: {local_zip_path.name}")
            
            publish_status(f"[*] Uploading archive to GCS...")
            storage_client = storage.Client()
            bucket = storage_client.bucket(OUTPUT_BUCKET_NAME)
            zip_blob = bucket.blob(f"organized_outputs/{local_zip_path.name}")
            zip_blob.upload_from_filename(str(local_zip_path))
            
            publish_status(f"[*] Generating secure download link...")
            download_url = zip_blob.generate_signed_url(version="v4", expiration=datetime.timedelta(hours=1), method="GET")
            publish_status(f"DOWNLOAD_URL::{download_url}")
            
            
            # publish_status("✅ Full processing complete.")


            
            # # 2. Organize the file in Google Cloud Storage
            # publish_status(f"[WORKER] Organizing file in cloud storage using summary...")
            # storage_client = storage.Client()
            # bucket = storage_client.bucket(OUTPUT_BUCKET_NAME)
            # source_blob = bucket.blob(original_filename)

            # # Create the new "folder" structure

            # labels_str = "_".join(categories["labels"][:3])  # Use top 3 labels

            # destination_path = (
            #     f"{labels_str}/"
            #     f"{original_filename}"
            # )
            
            
            # # Copy the blob to the new path and delete the old one
            # bucket.copy_blob(source_blob, bucket, new_name=destination_path)
            # source_blob.delete()
            
            # # print(f"✅ Video moved to: gs://{OUTPUT_BUCKET_NAME}/{destination_path}")
            # publish_status(f"✅ Video moved successfully.")
            publish_status("✅ Full processing complete.")


        except Exception as e:
            print(f"❌ Error processing {gcs_uri}: {e}")
            error_message = f"❌ An unhandled error occurred: {e}"
            publish_status(error_message)
        finally:

            if local_video_path and local_video_path.exists():
                publish_status(f"[WORKER] Cleaning up temporary file: {local_video_path}")
                local_video_path.unlink()
            # ALWAYS publish a "DONE" message to tell the frontend to close the connection.
            publish_status("DONE")


if __name__ == "__main__":
    main()