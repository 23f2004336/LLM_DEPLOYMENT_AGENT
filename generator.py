# generator.py
# generator.py (refined & safe)
# generator.py (final, fixed, and safe)
import os, json, re
import google.generativeai as genai
from dotenv import load_dotenv, find_dotenv

load_dotenv(find_dotenv(), override=True)

API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    print("❌ [ERROR] GEMINI_API_KEY is missing. Please add it to your .env file.")
else:
    try:
        genai.configure(api_key=API_KEY)
        print("✅ [INFO] Gemini API key detected and configured.")
    except Exception as e:
        print(f"⚠️ [WARN] Failed to configure Gemini API key: {e}")

def generate_app_files(brief: str, attachments: list):
    """
    Generates functional HTML/JS/CSS files using Gemini 2.5 Flash.
    If generation fails, falls back to a fully working Chart.js UI.
    """
    if not API_KEY:
        return _fallback_app(brief)

    try:
        genai.configure(api_key=API_KEY)
        model = genai.GenerativeModel("gemini-2.5-flash")

        prompt = f"""
You are an expert frontend developer.
Create a complete, minimal static web app that satisfies this brief:

{brief}

Requirements:
- Output a JSON mapping of file name → content (e.g. index.html, script.js, style.css).
- The app must be standalone (works from GitHub Pages).
- Use Bootstrap 5 (via jsdelivr CDN) for layout.
- Use Chart.js if charts are mentioned.
- Use readable variable names and comments.
- Return only JSON (no markdown fences or extra text).
"""

        response = model.generate_content(prompt, request_options={"timeout": 120})
        text = response.text.strip()

        # Try to find a valid JSON block
        match = re.search(r"\{[\s\S]*\}", text)
        if not match:
            raise ValueError("No valid JSON found in Gemini output")

        files = json.loads(match.group(0))
        if not isinstance(files, dict) or "index.html" not in files:
            raise ValueError("Gemini output missing required index.html")

        return files

    except Exception as e:
        print(f"[WARN] Gemini generation failed: {e}")
        return _fallback_app(brief)


def _fallback_app(brief: str):
    """Static fallback Chart.js UI (works offline)."""
    html = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{brief}</title>
  <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
</head>
<body class="p-4 bg-light">
  <div class="container">
    <h2 class="text-center mb-4">{brief}</h2>
    <p class="text-muted text-center">Upload a CSV file (region,sales)</p>
    <input type="file" id="csvFile" accept=".csv" class="form-control mb-4">
    <canvas id="chart" height="120"></canvas>
  </div>
  <script>
  document.getElementById('csvFile').addEventListener('change', function(e) {{
    const file = e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = function(ev) {{
      const rows = ev.target.result.trim().split('\\n').slice(1);
      const regionMap = {{}};
      rows.forEach(r => {{
        const [region, sales] = r.split(',');
        if(!regionMap[region]) regionMap[region] = [];
        regionMap[region].push(parseFloat(sales));
      }});
      const labels = Object.keys(regionMap);
      const averages = labels.map(r => {{
        const vals = regionMap[r];
        return vals.reduce((a,b)=>a+b,0)/vals.length;
      }});
      const ctx = document.getElementById('chart');
      new Chart(ctx, {{
        type: 'bar',
        data: {{ labels, datasets: [{{ label: 'Average Sales', data: averages }}] }},
        options: {{ plugins: {{ title: {{ display: true, text: 'Average Sales per Region' }} }} }}
      }});
    }};
    reader.readAsText(file);
  }});
  </script>
</body>
</html>""".format(brief=brief)

    return {"index.html": html}
