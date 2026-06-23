from pathlib import Path
from crewai import Agent, Crew, Process, Task, LLM
from crewai.project import CrewBase, agent, crew, task
from dotenv import load_dotenv
from linkedin_post.tools.linkedin_tool import LinkedInPostTool
import os

load_dotenv()

BASE_DIR = Path(__file__).parent

groq_llm = LLM(
    model="groq/llama-3.3-70b-versatile",
    api_key=os.getenv("GROQ_API_KEY"),
)


@CrewBase
class LinkedinPostCrew:

    agents_config = str(BASE_DIR / "config" / "agents.yaml")
    tasks_config  = str(BASE_DIR / "config" / "tasks.yaml")

    # ── Agents ────────────────────────────────────────────────────────────────

    @agent
    def content_analyst(self) -> Agent:
        return Agent(
            config=self.agents_config["content_analyst"],
            llm=groq_llm,
            verbose=True,
            allow_delegation=False,
            max_iter=1,
        )

    @agent
    def copywriter(self) -> Agent:
        return Agent(
            config=self.agents_config["copywriter"],
            llm=groq_llm,
            verbose=True,
            allow_delegation=False,
            max_iter=1,
            max_rpm=5,
        )

    @agent
    def publisher(self) -> Agent:
        return Agent(
            config=self.agents_config["publisher"],
            llm=groq_llm,
            tools=[LinkedInPostTool()],
            verbose=True,
            allow_delegation=False,
            max_iter=1,
            max_rpm=5,
        )

    # ── Tasks ─────────────────────────────────────────────────────────────────

    @task
    def analyse_task(self) -> Task:
        return Task(config=self.tasks_config["analyse_task"])

    @task
    def copywriting_task(self) -> Task:
        return Task(config=self.tasks_config["copywriting_task"])

    @task
    def publish_task(self) -> Task:
        return Task(config=self.tasks_config["publish_task"])

    # ── Crew ──────────────────────────────────────────────────────────────────

    @crew
    def crew(self) -> Crew:
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            verbose=True,
        )