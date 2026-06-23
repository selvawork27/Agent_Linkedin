import os
import requests
from dotenv import load_dotenv
from crewai.tools import BaseTool
from pydantic import BaseModel, Field

load_dotenv()


def get_access_token() -> str:
    token = os.getenv("LINKEDIN_ACCESS_TOKEN")
    if not token:
        raise Exception("LINKEDIN_ACCESS_TOKEN missing in .env")
    return token


def get_author_urn() -> str:
    access_token = get_access_token()
    response = requests.get(
        "https://api.linkedin.com/v2/userinfo",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    response.raise_for_status()
    person_id = response.json().get("sub")
    print(f"  👤 Posting as person: {person_id}")
    return f"urn:li:person:{person_id}"


def post_to_linkedin(post_content: str) -> str:
    try:
        access_token = get_access_token()
        author_urn   = get_author_urn()

        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "X-Restli-Protocol-Version": "2.0.0",
        }

        payload = {
            "author": author_urn,
            "lifecycleState": "PUBLISHED",
            "specificContent": {
                "com.linkedin.ugc.ShareContent": {
                    "shareCommentary": {"text": post_content},
                    "shareMediaCategory": "NONE"
                }
            },
            "visibility": {
                "com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"
            }
        }

        print("  📝 Publishing text post to LinkedIn...")
        response = requests.post(
            "https://api.linkedin.com/v2/ugcPosts",
            headers=headers,
            json=payload,
        )

        print(f"  📤 Response: {response.status_code}")

        if response.status_code == 201:
            post_id = response.json().get("id")
            return f"✅ Posted to LinkedIn! Post ID: {post_id}"
        else:
            return f"❌ Failed: {response.status_code} - {response.text}"

    except Exception as e:
        return f"❌ Error: {str(e)}"


class LinkedInPostInput(BaseModel):
    post_content: str = Field(
        ...,
        description="The full LinkedIn post text to publish."
    )


class LinkedInPostTool(BaseTool):
    name: str = "LinkedIn Post Publisher"
    description: str = (
        "Publishes a text post to LinkedIn. "
        "Provide the post content and returns confirmation with post ID on success."
    )
    args_schema: type[BaseModel] = LinkedInPostInput

    def _run(self, post_content: str) -> str:
        return post_to_linkedin(post_content)