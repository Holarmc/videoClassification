from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from langchain_community.chat_models import ChatLiteLLM
from pathlib import Path 
import os 
import yaml


# Path to environment variables


class VideoSceneInterpretationAutomationSystemCrew():
    """VideoSceneInterpretationAutomationSystem crew"""
    agents_config = 'config/agents.yaml'
    # tasks_config = 'config/tasks.yaml'

    # === ADD LLM CONFIGURATION ===
    # This creates a shared LLM instance for all agents.
    # It automatically reads the OPENAI_API_KEY and OPENAI_MODEL_NAME from your .env file.
    def __init__(self):
        config_path = Path(__file__).parent / self.agents_config
        
        # 2. Open the file, load the YAML content, and store it in self.agents_config.
        with open(config_path, 'r') as f:
            self.agents_config = yaml.safe_load(f)

        # The environment variables will be loaded by the time this is called.
        self.llm = ChatLiteLLM(
            model=f"gemini/{os.getenv('GEMINI_MODEL_NAME', 'gemini-1.5-pro-latest')}"
        )

#     llm = ChatGoogleGenerativeAI(
#         model=os.getenv('GEMINI_MODEL_NAME', 'gemini-pro'),
#         google_api_key=os.getenv("GEMINI_API_KEY"),
#         temperature=0.2
# )
    def sceneclassifier(self) -> Agent:
        return Agent(
            config=self.agents_config['sceneclassifier'],
            llm=self.llm, 
            allow_delegation=False,
            verbose=True
        )

    
    def scenesummarizer(self) -> Agent:
        return Agent(
            config=self.agents_config['scenesummarizer'],
            llm=self.llm, # <-- Assign the LLM to the agent
            allow_delegation=False,
            verbose=True
        )


    # def classify_task(self, agent: Agent, video_data_json: str) -> Task:
    #     task_config = self.tasks_config['classify_scene_task']
    #     # We manually inject the dynamic data into the description
    #     task_config['description'] = task_config['description'].format(video_data_json=video_data_json)
    #     return Task(
    #         config=task_config,
    #         agent=agent
    #     )
        
    # def summarize_task(self, agent: Agent, context: Task) -> Task:
    #     return Task(
    #         config=self.tasks_config['summarize_scene_task'],
    #         agent=agent,
    #         context=[context] # The context is the completed classification task
    #     )

    # @task
    # def classify_scene_task(self) -> Task:
    #     return Task(
    #         config=self.tasks_config['classify_scene_task'],
    #         agent=self.sceneclassifier() # Assign the correct agent
    #     )

    # @task
    # def summarize_scene_task(self) -> Task:
    #     return Task(
    #         config=self.tasks_config['summarize_scene_task'],
    #         agent=self.scenesummarizer() # Assign the correct agent
    #     )

    # @crew
    # def crew(self) -> Crew:
    #     """Creates the VideoSceneInterpretationAutomationSystem crew"""
    #     return Crew(
    #         agents=self.agents,
    #         tasks=self.tasks,
    #         process=Process.sequential,
    #         verbose=True,
    #     )