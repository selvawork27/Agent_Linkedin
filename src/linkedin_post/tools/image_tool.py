import os
import time
import requests
from pathlib import Path
from dotenv import load_dotenv
from crewai.tools import BaseTool
from pydantic import BaseModel, Field

load_dotenv()


def generate_image(prompt: str) -> str | None:
    api_key = os.getenv("STABILITY_API_KEY")

    if not api_key:
        print("⚠️ STABILITY_API_KEY missing")
        return None

    enhanced_prompt = (
        "Professional LinkedIn banner, corporate branding, "
        "clean modern minimalist style, high quality, "
        f"{prompt}"
    )

    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)

    image_path = output_dir / "linkedin_post_image.png"

    url = "https://api.stability.ai/v2beta/stable-image/generate/core"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "image/*",
    }

    data = {
        "prompt": enhanced_prompt,
        "output_format": "png",
    }

    for attempt in range(3):
        try:
            print(f"🖼 Generating image... attempt {attempt+1}/3")

            response = requests.post(
                url,
                headers=headers,
                files={"none": ("", "")}, 
                data=data,
                timeout=120,
            )

            if response.status_code == 200:
                image_path.write_bytes(response.content)
                print(f"✅ Image saved: {image_path}")
                return str(image_path.resolve())

            if response.status_code == 429:
                print("⚠️ Stability rate limit hit. Waiting 15 seconds...")
                print(response.text)
                time.sleep(15)
                continue

            print(f"❌ Stability error {response.status_code}")
            print(response.text)
            return None

        except Exception as e:
            print("❌ Image exception:", e)
            time.sleep(5)

    return None


class ImageGeneratorInput(BaseModel):
    prompt: str = Field(
        ...,
        description="Short visual prompt for LinkedIn image"
    )


class ImageGeneratorTool(BaseTool):
    name: str = "linked_in_image_generator"
    description: str = "Generate professional LinkedIn image"
    args_schema: type[BaseModel] = ImageGeneratorInput

    def _run(self, prompt: str) -> str:
        path = generate_image(prompt)

        if path:
            return path

        return "IMAGE_FAILED"