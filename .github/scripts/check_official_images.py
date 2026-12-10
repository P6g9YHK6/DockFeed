"""Check that every repo in OFFICIAL_IMAGES still exists, has not been renamed
and is not archived. Run weekly by official-images.yml; exits 1 with one line
per problem so the failed run says what to fix in dockfeed/source.py."""

import ast
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2] / "dockfeed" / "source.py"


def official_images() -> dict[str, str]:
    tree = ast.parse(SOURCE.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "OFFICIAL_IMAGES":
            return ast.literal_eval(node.value)
    sys.exit("OFFICIAL_IMAGES not found in dockfeed/source.py")


def check(image: str, url: str) -> str | None:
    repo = url.removeprefix("https://github.com/")
    request = urllib.request.Request(f"https://api.github.com/repos/{repo}")
    if token := os.environ.get("GITHUB_TOKEN"):
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
    except urllib.error.HTTPError as e:
        return f"{image}: {url} answers HTTP {e.code}"
    # The API follows renames, so a different full_name means the repo moved
    if data["full_name"].lower() != repo.lower():
        return f"{image}: {url} moved to https://github.com/{data['full_name']}"
    if data["archived"]:
        return f"{image}: {url} is archived"
    return None


def main() -> int:
    images = official_images()
    problems = [p for image, url in images.items() if (p := check(image, url))]
    for problem in problems:
        print(problem)
    print(f"{len(images)} official images checked, {len(problems)} to fix")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
