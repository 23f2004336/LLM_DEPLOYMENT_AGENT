# github_helpers.py
# github_helpers.py (safe + improved)
import os, tempfile, subprocess, shutil, requests, pathlib, time

GITHUB_API = "https://api.github.com"

def run(cmd, cwd=None):
    """Run a shell command safely."""
    res = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed:\n{cmd}\n{res.stderr}")
    return res.stdout.strip()

def create_and_push_repo(repo_name, files, user, token):
    """Create or update a GitHub repo with provided files."""
    headers = {"Authorization": f"token {token}"}
    api_url = f"{GITHUB_API}/repos/{user}/{repo_name}"

    # Check if repo exists
    r = requests.get(api_url, headers=headers)
    exists = r.status_code == 200
    if not exists:
        r = requests.post(f"{GITHUB_API}/user/repos",
                          json={"name": repo_name, "private": False},
                          headers=headers)
        if r.status_code not in (200, 201):
            raise RuntimeError(f"Failed to create repo: {r.status_code} {r.text}")

    tmp_root = os.path.join(os.getcwd(), "tmp_repos")
    os.makedirs(tmp_root, exist_ok=True)
    tmpdir = tempfile.mkdtemp(dir=tmp_root)

    try:
        # Configure Git
        run('git init', tmpdir)
        run('git checkout -b main', tmpdir)
        run('git config user.email "autobot@noreply.github.com"', tmpdir)
        run('git config user.name "AutoBuilder"', tmpdir)

        # Write files
        for name, content in files.items():
            path = pathlib.Path(tmpdir) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")

        # Commit and push
        run("git add .", tmpdir)
        try:
            run('git commit -m "Automated commit"', tmpdir)
        except Exception:
            pass  # no changes

        remote_url = f"https://{user}:{token}@github.com/{user}/{repo_name}.git"
        run(f"git remote add origin {remote_url} || echo remote exists", tmpdir)
        run("git push -u origin main --force", tmpdir)

        commit = run("git rev-parse HEAD", tmpdir)

    finally:
        # Windows-safe cleanup
        for attempt in range(3):
            try:
                shutil.rmtree(tmpdir)
                break
            except PermissionError:
                print(f"[WARN] Cleanup failed (attempt {attempt+1}), retrying...")
                time.sleep(2)
            except Exception as e:
                print(f"[WARN] Skipping cleanup: {e}")
                break

    return f"https://github.com/{user}/{repo_name}", commit

def enable_pages(user, repo_name, token):
    """Enable GitHub Pages and verify it."""
    url = f"{GITHUB_API}/repos/{user}/{repo_name}/pages"
    headers = {"Authorization": f"token {token}"}
    r = requests.post(url, json={"source": {"branch": "main", "path": "/"}}, headers=headers)
    if r.status_code not in (201, 204, 409):
        raise RuntimeError(f"Failed to enable Pages: {r.status_code} {r.text}")

    pages_url = f"https://{user}.github.io/{repo_name}/"
    for _ in range(10):
        try:
            res = requests.get(pages_url, timeout=5)
            if res.status_code == 200:
                return pages_url
        except requests.RequestException:
            pass
        time.sleep(3)
    return pages_url
