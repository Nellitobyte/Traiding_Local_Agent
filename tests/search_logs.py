import os
import sys

def search_text(root_dir, text):
    print(f"Searching for '{text}' in {root_dir}...")
    for root, dirs, files in os.walk(root_dir):
        if ".git" in dirs:
            dirs.remove(".git")
        if ".venv" in dirs:
            dirs.remove(".venv")
        for file in files:
            path = os.path.join(root, file)
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
                    if text in content:
                        print(f"Found in: {path}")
                        # print first occurrence context
                        lines = content.splitlines()
                        for idx, line in enumerate(lines):
                            if text in line:
                                print(f"  Line {idx+1}: {line.strip()}")
            except Exception as e:
                pass

if __name__ == "__main__":
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    search_text(project_root, "Cannot retrieve pricing information for this currency")
    search_text(project_root, "pricing information")
    search_text(project_root, "currency")
