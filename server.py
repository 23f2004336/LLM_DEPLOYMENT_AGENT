# server.py
# server.py
import os
import pathlib
from dotenv import load_dotenv

# ✅ Load environment variables before any other imports
env_path = pathlib.Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)
print(f"[DEBUG] .env loaded from {env_path}")
print(f"[DEBUG] GEMINI_API_KEY loaded at startup: {os.getenv('GEMINI_API_KEY')}")

from fastapi import FastAPI, Request, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import hashlib, requests, time
from generator import generate_app_files
from github_helpers import create_and_push_repo, enable_pages
from utils import verify_secret, log_to_file

GITHUB_USER = os.getenv("GITHUB_USER")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")

app = FastAPI(title="LLM Deployment Agent")

# Pydantic model for incoming JSON
class Task(BaseModel):
    email: str
    task: str
    round: int
    nonce: str
    brief: str
    evaluation_url: str
    checks: list = []
    attachments: list = []

@app.post("/api-endpoint")
async def receive_task(req: Request, x_eval_secret: str = Header(None)):
    """
    Main endpoint that receives a project brief and builds/deploys the app.
    """
    if not verify_secret(x_eval_secret):
        raise HTTPException(status_code=401, detail="Invalid or missing secret")

    try:
        data = await req.json()
        task = Task(**data)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid payload: {e}")

    repo_name = f"{task.task}"  # same repo for all rounds

    try:
        # Step 1: Generate files
        files = generate_app_files(task.brief, task.attachments)
        files["LICENSE"] = "MIT License\n\nPermission is hereby granted..."
        files["README.md"] = f"# {task.task}\n\nAuto-generated app.\n\nBrief:\n{task.brief}"

        # Step 2: Push to GitHub
        repo_url, commit = create_and_push_repo(repo_name, files, GITHUB_USER, GITHUB_TOKEN)
        pages_url = enable_pages(GITHUB_USER, repo_name, GITHUB_TOKEN)

        # Step 3: Log activity
        log_to_file("tasks", task.dict())
        log_to_file("repos", {
            "email": task.email,
            "task": task.task,
            "round": task.round,
            "nonce": task.nonce,
            "repo_url": repo_url,
            "commit_sha": commit,
            "pages_url": pages_url
        })

        # Step 4: Prepare final response payload
        payload = {
            "email": task.email,
            "task": task.task,
            "round": task.round,
            "nonce": task.nonce,
            "repo_url": repo_url,
            "commit_sha": commit[:7],
            "pages_url": pages_url
        }

        # Step 5: Notify evaluation API with exponential backoff
        for delay in [1, 2, 4, 8]:
            try:
                r = requests.post(task.evaluation_url, json=payload, timeout=10)
                if r.status_code == 200:
                    print(f"[INFO] Evaluation API acknowledged at {task.evaluation_url}")
                    break
            except Exception as e:
                print(f"[WARN] Callback failed ({e}), retrying in {delay}s...")
            time.sleep(delay)

        print("✅ Returning response:", payload)
        return JSONResponse(content=payload, status_code=200)

    except Exception as e:
        print(f"[ERROR] {e}")
        return JSONResponse(status_code=500, content={
            "error": str(e),
            "email": task.email,
            "task": task.task,
            "round": task.round,
            "nonce": task.nonce
        })
