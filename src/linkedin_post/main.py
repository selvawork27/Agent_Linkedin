from pathlib import Path
from linkedin_post.crew import LinkedinPostCrew


def run_linkedin_post(data: dict):

    uploads_dir = Path(__file__).parent.parent.parent / "uploads"

    selected_file = data.get("selected_file")

    if not selected_file:
        raise Exception("No file selected")

    file_path = uploads_dir / selected_file

    if not file_path.exists():
        raise Exception(f"File not found: {selected_file}")

    file_content = file_path.read_text(
        encoding="utf-8",
        errors="ignore"
    )

    inputs = {
        "product_name": data.get("product_name", "SmartHMS"),
        "content": file_content,
        "post_length": str(data.get("post_length", "450")),
        "tone": data.get("tone", "professional"),
        "emojis": data.get("emojis", ""),
        "auto_post": str(data.get("auto_post", False)).lower(),
    }

    print("\n" + "=" * 60)
    print("🚀 LINKEDIN POST GENERATOR")
    print("=" * 60)
    print(f"Selected File : {selected_file}")
    print(f"Product       : {inputs['product_name']}")
    print(f"Tone          : {inputs['tone']}")
    print(f"Length        : {inputs['post_length']}")
    print(f"Auto Post     : {inputs['auto_post']}")
    print("=" * 60 + "\n")

    result = LinkedinPostCrew().crew().kickoff(inputs=inputs)

    return result