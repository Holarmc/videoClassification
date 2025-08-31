# crewai_services/src/video_scene_interpretation_automation_system/task_executor.py

import json
import yaml
import re
from pathlib import Path
from crewai import Crew, Process, Task
from .crew import VideoSceneInterpretationAutomationSystemCrew # Using your original class name

def execute_crew_with_video_data(video_api_output: dict) -> tuple[dict, str]:
    """
    Orchestrates the entire CrewAI workflow: loads configs, creates agents and tasks,
    and runs them sequentially to return both results.
    """
    print("[ORCHESTRATOR] Starting CrewAI workflow...")

    # --- 1. Load Configurations ---
    config_dir = Path(__file__).parent / 'config'
    with open(config_dir / 'tasks.yaml', 'r') as f:
        tasks_config = yaml.safe_load(f)

    # --- 2. Create Agents ---
    agent_provider = VideoSceneInterpretationAutomationSystemCrew()
    classifier_agent = agent_provider.sceneclassifier()
    summarizer_agent = agent_provider.scenesummarizer()

    # --- 3. Create and Execute Task 1 (Classifier) ---
    print("\n--- Running Task 1: SceneClassifier ---")
    
    # === THE FIX IS HERE ===
    # Use the consistent variable name 'task1_config'.
    task1_config = tasks_config['classify_scene_task']
    
    video_data_json_str = json.dumps(video_api_output, indent=2)
    # Now this line will work correctly.
    formatted_description = task1_config['description'].format(video_data_json=video_data_json_str)
    
    classification_task = Task(
        description=formatted_description,
        expected_output=task1_config['expected_output'],
        agent=classifier_agent
    )
    
    classification_result_object = Crew(
        agents=[classifier_agent],
        tasks=[classification_task],
        process=Process.sequential,
        verbose=True
    ).kickoff()


    # #convert the retunr object to string
    classification_result_str = classification_result_object.raw


    
    print(f"[ORCHESTRATOR] Task 1 (Classifier) raw output: {classification_result_str}")
    
    try:
         # This regex finds a JSON object enclosed in ```json ... ``` markdown
        match = re.search(r'```json\s*(\{.*?\})\s*```', classification_result_str, re.DOTALL)
        
        if match:
            # If a markdown block is found, extract the JSON from it
            json_str = match.group(1)
        else:
            # If no markdown, assume the whole string might be the JSON
            # (or at least contains it) and find the first valid JSON object
            brace_match = re.search(r'(\{.*?\})', classification_result_str, re.DOTALL)
            if brace_match:
                json_str = brace_match.group(1)
            else:
                # If we can't find any JSON-like object, we fail
                raise json.JSONDecodeError("No JSON object found in agent's output", classification_result_str, 0)

        enriched_data_dict = json.loads(json_str)
        print("[ORCHESTRATOR] ✅ Successfully extracted and parsed JSON from agent output.")
        # enriched_data_dict = json.loads(classification_result_str)
    except json.JSONDecodeError:
        print("❌ ERROR: Agent 1 did not return valid JSON. Aborting.")
        return {"error": "Agent 1 failed to produce valid JSON"}, "error_summary"

    # --- 4. Create and Execute Task 2 (Summarizer) ---
    print("\n--- Running Task 2: SceneSummarizer ---")
    task2_config = tasks_config['summarize_scene_task']
    summarization_task = Task(
        description=task2_config['description'],
        expected_output=task2_config['expected_output'],
        agent=summarizer_agent,
        context=[classification_task]
    )

    final_summary_object = Crew(
        agents=[summarizer_agent],
        tasks=[summarization_task],
        process=Process.sequential,
        verbose=True
    ).kickoff()

    final_summary_str = final_summary_object.raw
    
    print(f"[ORCHESTRATOR] Task 2 (Summarizer) raw output: {final_summary_str}")

    # --- 5. Return Both Results ---
    return enriched_data_dict, str(final_summary_str).strip()