import requests
import os
from dotenv import load_dotenv
from crewai.tools import BaseTool
from pydantic import BaseModel, Field

load_dotenv()

GITHUB_REPO  = os.getenv("GITHUB_REPO")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")


def get_headers() -> dict:
    headers = {"Accept": "application/vnd.github+json"}
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    return headers


def get_latest_release() -> dict | None:
    url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
    response = requests.get(url, headers=get_headers())
    if response.status_code == 200:
        data = response.json()
        return {
            "tag": data.get("tag_name", ""),
            "name": data.get("name", ""),
            "body": data.get("body", ""),
            "published_at": data.get("published_at", ""),
        }
    return None


def get_commits_since_last_n(n: int = 5) -> list:
    url = f"https://api.github.com/repos/{GITHUB_REPO}/commits?per_page={n}"
    response = requests.get(url, headers=get_headers())
    if response.status_code != 200:
        return []
    commits = []
    for c in response.json():
        message = c["commit"]["message"]
        if message.startswith("Merge"):
            continue
        first_line = message.split("\n")[0].strip()
        commits.append(first_line)
    return commits[:n]


def get_release_notes() -> str:
    """Standalone function — used in main.py directly."""
    print("\n  📡 Fetching release notes from GitHub...")
    sections = []

    release = get_latest_release()
    if release and release["body"]:
        print(f"  ✅ Found release: {release['tag']} — {release['name']}")
        sections.append(
            f"Latest Release: {release['tag']} — {release['name']}\n"
            f"Published: {release['published_at'][:10]}\n\n"
            f"{release['body']}"
        )
    else:
        print("  ℹ️  No formal release found — using commits only")

    commits = get_commits_since_last_n(n=5)
    if commits:
        print(f"  ✅ Found {len(commits)} commits")
        commit_lines = "\n".join(f"- {c}" for c in commits)
        sections.append(f"Recent Commits:\n{commit_lines}")
    else:
        print("  ℹ️  No commits found")

    if not sections:
        return "No release notes or commits found."

    return "\n\n---\n\n".join(sections)


class GitHubReleaseInput(BaseModel):
    repo: str = Field(
        default="",
        description="GitHub repo in format owner/repo. Leave empty to use GITHUB_REPO from .env"
    )


class GitHubReleaseTool(BaseTool):
    name: str = "GitHub Release Fetcher"
    description: str = (
        "Fetches the latest release notes and last 5 commit messages "
        "from a GitHub repository. Use this to get what changed recently."
    )
    args_schema: type[BaseModel] = GitHubReleaseInput

    def _run(self, repo: str = "") -> str:
        global GITHUB_REPO
        if repo:
            GITHUB_REPO = repo
        return get_release_notes()