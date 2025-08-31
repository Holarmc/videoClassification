import os
import sys
import json
from dotenv import load_dotenv
from pathlib import Path


# === DYNAMIC PATH MODIFICATION TO FIND THE CREWAI PROJECT ===
# 1. Get the path to the current file (videoclassification/src/workers/main.py)
current_file_path = Path(__file__).resolve()
# 2. Get the root of the videoclassification project
analysis_service_root = current_file_path.parent.parent
# 3. Get the root of the parent 'backend_services' directory
project_root = analysis_service_root.parent
# 4. Construct the path to the CrewAI project's source folder
crewai_services_src_path = project_root / 'crewai_services' / 'src'

# 5. Add the CrewAI source path to the Python import path
if str(crewai_services_src_path) not in sys.path:
    sys.path.insert(0, str(crewai_services_src_path))
    print(f"[*] Added CrewAI source path to system path: {crewai_services_src_path}")

# Now you can import directly from the other project
from video_scene_interpretation_automation_system.task_executor import execute_crew_with_video_data

# updating .env path
dotenv_path = project_root / '.env'

print(f"[*] Attempting to load .env file from: {dotenv_path}")

# Check if the file actually exists before trying to load it
if not dotenv_path.is_file():
    print(f"[!] WARNING: .env file not found at the expected path.")
    
load_dotenv(dotenv_path=dotenv_path)



#============================================================================
#  2. MOCK DATA: REALISTIC VIDEO API OUTPUT (Input to Agent 1)
# ==============================================================================
# This dictionary simulates the real, raw output from your 'parse_analysis_results'
# function. Notice it does NOT contain 'action' or 'scenery' keys.

# --- Scenario 1: The user's provided example (Food & Phone) ---
mock_data_to_test = {
  "labels": ["food", "cuisine", "smartphone", "gadget", "mobile device", "mobile phone", "communication device"],
  "motion": "high",
  "camera_movement": "static",
  "lighting": "normal",
  "object_count": 25,
  "shot_count": 2,
  "avg_motion_score": 0.0107
}

# --- You can create other realistic scenarios to test ---
# --- Scenario 2: A Beach Scene ---
# mock_data_to_test = {
#   "labels": ["person", "running", "sand", "ocean", "waves", "sun", "sky", "recreation"],
#   "motion": "high",
#   "camera_movement": "moving",
#   "lighting": "bright",
#   "object_count": 5,
#   "shot_count": 3,
#   "avg_motion_score": 0.85
# }

# --- Scenario 3: An Office Scene ---
# mock_data_to_test = {
#   "labels": ["person", "computer", "desk", "keyboard", "chair", "typing", "indoors"],
#   "motion": "low",
#   "camera_movement": "static",
#   "lighting": "normal",
#   "object_count": 6,
#   "shot_count": 1,
#   "avg_motion_score": 0.1
# }



if __name__ == "__main__":
    print("\n" + "="*50)
    print("  🚀 Starting Local CrewAI Pipeline Test  🚀")
    print("="*50)

    print("\n[INFO] Providing this mock Video API data to the first agent (SceneClassifier):")
    print(json.dumps(mock_data_to_test, indent=2))
    print("-" * 50)

    # This function will trigger the full sequential crew:
    # 1. It passes the mock data to the 'classify_scene_task'.
    # 2. 'classify_scene_task' enriches the data with 'action' and 'scenery'.
    # 3. The output of that task is automatically passed to 'summarize_scene_task'.
    # 4. The function returns the final result from the 'summarize_scene_task'.
    enriched_data, final_summary = execute_crew_with_video_data(mock_data_to_test)

    print("\n" + "="*50)
    print("  🎉 CrewAI Pipeline Test Complete! 🎉")
    print("="*50)
    
    print("\n[RESULT 1] Enriched Data from SceneClassifier Agent:")
    print(json.dumps(enriched_data, indent=2))
    
    print("\n[RESULT 2] Final Summary from SceneSummarizer Agent:")
    print(f"'{final_summary}'")
    print("\n")
