"""
AI Agent — CrewAI agent, enhanced prompt for premium CSS, parsing, and validation.
"""
from __future__ import annotations

import re
import threading
from pathlib import Path, PurePosixPath

from crewai import Agent, Crew, LLM, Process, Task

from config import OLLAMA_MODEL, OLLAMA_BASE_URL, AI_TIMEOUT
from cli import bold, start_spinner, stop_spinner, ok, info, stage_banner
import events
from utils import save_debug_output


# ══════════════════════════════════════════════════════════════════════════════
#  AGENT CONSTRUCTION
# ══════════════════════════════════════════════════════════════════════════════

def build_agent() -> Agent:
    llm = LLM(model=OLLAMA_MODEL, base_url=OLLAMA_BASE_URL)
    return Agent(
        role="Senior Frontend Designer & Developer",
        goal=(
            "Generate stunning, visually polished static HTML/CSS/JS websites "
            "that look professionally designed — using modern CSS techniques, "
            "beautiful typography, smooth gradients, and micro-animations."
        ),
        backstory=(
            "You are an elite frontend developer and UI designer with 15 years of experience. "
            "You have a perfectionist eye for visual design — every website you build looks "
            "like it was crafted by a top design agency. You use modern CSS features: custom "
            "properties, gradients, glassmorphism, smooth transitions, and responsive "
            "layouts with CSS Grid and Flexbox. You never deliver generic, plain-looking sites. "
            "Every project you touch has professional typography (Google Fonts), rich color "
            "palettes, depth through shadows and layers, and subtle animations that make the "
            "interface feel alive. You return output ONLY in the exact multi-file format "
            "requested — no extra text, no JSON, no markdown prose."
        ),
        llm=llm,
        verbose=False,
    )


# ══════════════════════════════════════════════════════════════════════════════
#  PREMIUM CSS REFERENCE (injected into prompt)
# ══════════════════════════════════════════════════════════════════════════════

CSS_QUALITY_REFERENCE = """
/* ── DESIGN SYSTEM — your CSS MUST follow this quality bar ─────────────── */
/* Import a modern Google Font */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap');

:root {
  /* Color palette — rich, harmonious, NOT plain red/blue/green */
  --color-bg:       #0a0a0f;
  --color-surface:  #12121a;
  --color-card:     rgba(255, 255, 255, 0.04);
  --color-border:   rgba(255, 255, 255, 0.08);
  --color-text:     #e4e4e7;
  --color-muted:    #71717a;
  --color-primary:  #818cf8;
  --color-accent:   #f472b6;
  --gradient-hero:  linear-gradient(135deg, #667eea 0%, #764ba2 100%);

  /* Spacing scale */
  --space-xs: 0.25rem;  --space-sm: 0.5rem;
  --space-md: 1rem;     --space-lg: 2rem;
  --space-xl: 4rem;     --space-2xl: 6rem;

  /* Typography */
  --font-main: 'Inter', system-ui, sans-serif;
  --radius: 12px;
}

* { margin: 0; padding: 0; box-sizing: border-box; }

body {
  font-family: var(--font-main);
  background: var(--color-bg);
  color: var(--color-text);
  line-height: 1.7;
}

/* Glassmorphism card style */
.card {
  background: var(--color-card);
  backdrop-filter: blur(12px);
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  padding: var(--space-lg);
  transition: transform 0.3s ease, box-shadow 0.3s ease;
}
.card:hover {
  transform: translateY(-4px);
  box-shadow: 0 20px 40px rgba(0, 0, 0, 0.3);
}

/* Smooth entrance animation */
@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(24px); }
  to   { opacity: 1; transform: translateY(0); }
}
.animate-in { animation: fadeInUp 0.6s ease-out both; }

/* Responsive typography with clamp */
h1 { font-size: clamp(2rem, 5vw, 4rem); font-weight: 800; }
h2 { font-size: clamp(1.5rem, 3vw, 2.5rem); font-weight: 700; }

/* Gradient text */
.gradient-text {
  background: var(--gradient-hero);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}
/* ── END REFERENCE ─────────────────────────────────────────────────────── */
"""


# ══════════════════════════════════════════════════════════════════════════════
#  TASK PROMPT
# ══════════════════════════════════════════════════════════════════════════════

def _build_prompt(user_task: str, project_name: str) -> str:
    return f"""You are building a stunning, professional static website with plain HTML, CSS, and JavaScript.

User request:
{user_task}

Project name:
{project_name}

────────────────────────────────────────────────────────────────
CSS QUALITY REFERENCE — your styles.css MUST match this quality:
────────────────────────────────────────────────────────────────
{CSS_QUALITY_REFERENCE}

────────────────────────────────────────────────────────────────
DESIGN REQUIREMENTS:
────────────────────────────────────────────────────────────────
1. Import Google Font 'Inter' (or similar modern font) via @import URL in styles.css.
2. Define a :root block with CSS custom properties for colors, spacing, radii, and fonts.
3. Use a rich, curated color palette — NEVER plain red, blue, green. Use harmonious HSL colors.
4. Apply glassmorphism: semi-transparent backgrounds, backdrop-filter: blur(), subtle borders.
5. Add smooth gradients for backgrounds, hero sections, and accent text.
6. Include @keyframes animations for entrance effects (fadeInUp, slideIn, etc.).
7. Add hover transitions on cards, buttons, and links (transform, box-shadow, color changes).
8. Use CSS Grid or Flexbox for layout. Make it fully responsive with media queries.
9. Use clamp() for fluid typography sizing.
10. Add box-shadow for depth and layering on cards and sections.
11. Make the overall design feel premium, modern, and visually impressive — NOT a basic template.

────────────────────────────────────────────────────────────────
OUTPUT FORMAT — follow this EXACTLY, with no deviations:
────────────────────────────────────────────────────────────────

<<<FILE:index.html>>>
```html
<!-- your HTML here -->
```

<<<FILE:styles.css>>>
```css
/* your CSS here */
```

<<<FILE:script.js>>>
```javascript
// your JS here (omit this block entirely if JS is not needed)
```

────────────────────────────────────────────────────────────────
RULES:
────────────────────────────────────────────────────────────────
- Output ONLY the file blocks above. No explanation. No prose. No JSON.
- Every file block MUST begin with <<<FILE:filename>>> on its own line.
- Immediately after <<<FILE:filename>>> place a fenced code block.
- Allowed filenames: index.html, styles.css, script.js ONLY.
- Always include index.html and styles.css.
- Include script.js ONLY if interactivity is genuinely needed.
- Use semantic HTML5. Make the layout fully responsive.
- Link styles.css inside <head> of index.html.
- Link script.js at the bottom of <body> ONLY if it is included.
- Do NOT reference any file not included in the output.
- The website MUST look visually stunning and premium — not plain or generic.
"""


# ══════════════════════════════════════════════════════════════════════════════
#  RESULT EXTRACTION
# ══════════════════════════════════════════════════════════════════════════════

def extract_result_text(result: object) -> str:
    """Pull the string content from whatever CrewAI returns."""
    for attr in ("raw", "result", "output"):
        value = getattr(result, attr, None)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return str(result).strip()


# ══════════════════════════════════════════════════════════════════════════════
#  GENERATE
# ══════════════════════════════════════════════════════════════════════════════

def generate_site_files(
    agent: Agent, user_task: str, project_name: str, project_root: Path
) -> dict:
    stage_banner("AI GENERATE", "Asking the AI agent to design and code your website")
    info(f"Model  : {bold(OLLAMA_MODEL)}")
    info(f"Server : {bold(OLLAMA_BASE_URL)}")
    print(flush=True)

    events.emit("stage_start", {"stage": "AI GENERATE", "index": 2})
    events.emit("log", {"level": "info", "message": f"Using model: {OLLAMA_MODEL}"})

    task = Task(
        description=_build_prompt(user_task, project_name),
        expected_output=(
            "File blocks in <<<FILE:path>>> + fenced-code format only. "
            "No prose, no JSON, nothing else."
        ),
        agent=agent,
    )

    crew = Crew(
        agents=[agent],
        tasks=[task],
        process=Process.sequential,
        verbose=False,
    )

    result_box: list[str]       = []
    error_box:  list[Exception] = []

    def _run() -> None:
        try:
            result_box.append(extract_result_text(crew.kickoff()))
        except Exception as exc:
            error_box.append(exc)

    start_spinner("AI is thinking and writing your website code ...")
    events.emit("log", {"level": "info", "message": "AI is generating website code..."})

    worker = threading.Thread(target=_run, daemon=True)
    worker.start()
    worker.join(timeout=AI_TIMEOUT)

    if worker.is_alive():
        stop_spinner()
        events.emit("error", {"message": f"AI generation timed out after {AI_TIMEOUT}s"})
        raise RuntimeError(
            f"AI generation timed out after {AI_TIMEOUT}s.\n"
            "  - Is Ollama still running?  (ollama serve)\n"
            "  - Try a smaller/faster model or increase AI_TIMEOUT."
        )

    stop_spinner("AI finished generating code")
    events.emit("log", {"level": "success", "message": "AI finished generating code"})
    events.emit("stage_complete", {"stage": "AI GENERATE", "index": 2})

    if error_box:
        events.emit("error", {"message": str(error_box[0])})
        raise error_box[0]

    result_text = result_box[0] if result_box else ""
    save_debug_output(project_root, result_text)

    start_spinner("Parsing and validating AI response ...")
    try:
        data = parse_generated_files(result_text)
        validate_generated_files(data)
    finally:
        stop_spinner()

    ok(f"Validated {bold(str(len(data['files'])))} file(s) from AI")
    events.emit("log", {"level": "success", "message": f"Validated {len(data['files'])} file(s)"})
    return data


# ══════════════════════════════════════════════════════════════════════════════
#  PARSE & VALIDATE
# ══════════════════════════════════════════════════════════════════════════════

def parse_generated_files(text: str) -> dict:
    """Extract <<<FILE:path>>> + fenced code blocks from AI output."""
    text = text.strip()

    pattern = re.compile(
        r"<<<FILE:(.*?)>>>\s*```[a-zA-Z0-9]*\n(.*?)```",
        re.DOTALL,
    )
    matches = pattern.findall(text)

    if not matches:
        raise RuntimeError(
            "Model output was not in the expected <<<FILE:...>>> format.\n"
            f"Raw output (first 1200 chars):\n{text[:1200]}"
        )

    files = []
    for raw_path, raw_content in matches:
        path    = raw_path.strip().replace("\\", "/")
        content = raw_content.strip() + "\n"
        files.append({"path": path, "content": content})

    return {"files": files}


def validate_generated_files(data: dict) -> None:
    """Raise a descriptive RuntimeError if the file list is invalid or unsafe."""
    if not isinstance(data, dict) or "files" not in data:
        raise RuntimeError("Parsed output is missing the 'files' key.")

    files = data["files"]
    if not isinstance(files, list) or not files:
        raise RuntimeError("Parsed output has an empty 'files' list.")

    allowed   = {"index.html", "styles.css", "script.js"}
    seen: set[str] = set()

    for item in files:
        if not isinstance(item, dict):
            raise RuntimeError("Each file entry must be a dict.")
        if "path" not in item or "content" not in item:
            raise RuntimeError("Each file entry must have 'path' and 'content'.")
        if not isinstance(item["path"], str) or not isinstance(item["content"], str):
            raise RuntimeError("File 'path' and 'content' must be strings.")

        rel   = item["path"].strip().replace("\\", "/")
        parts = PurePosixPath(rel).parts

        if not rel:
            raise RuntimeError("A file entry has an empty path.")
        if rel.startswith("/") or ".." in parts:
            raise RuntimeError(f"Unsafe file path from model: {rel!r}")
        if rel not in allowed:
            raise RuntimeError(
                f"Unexpected file from model: {rel!r}. "
                f"Only allowed: {', '.join(sorted(allowed))}"
            )
        if rel in seen:
            raise RuntimeError(f"Duplicate file path: {rel!r}")
        seen.add(rel)

    missing = {"index.html", "styles.css"} - seen
    if missing:
        raise RuntimeError(
            f"Missing required file(s): {', '.join(sorted(missing))}"
        )

    html = next(
        (i["content"] for i in files
         if i["path"].strip().replace("\\", "/") == "index.html"),
        "",
    )
    if "styles.css" not in html:
        raise RuntimeError("index.html does not link styles.css.")
    if "script.js" in seen and "script.js" not in html:
        raise RuntimeError("script.js was generated but not linked in index.html.")


# ══════════════════════════════════════════════════════════════════════════════
#  WRITE FILES
# ══════════════════════════════════════════════════════════════════════════════

def write_generated_files(project_root: Path, data: dict) -> None:
    stage_banner("WRITE FILES", "Writing AI-generated website files to disk")
    events.emit("stage_start", {"stage": "WRITE FILES", "index": 3})

    for item in data["files"]:
        rel_path  = item["path"].strip().replace("\\", "/")
        content   = item["content"]
        file_path = project_root / rel_path
        file_path.write_text(content, encoding="utf-8")
        lines = content.count("\n") + 1 if content else 0
        ok(f"{bold(rel_path)}  ({lines} lines)")
        events.emit("file_written", {
            "filename": rel_path,
            "lines": lines,
            "size": len(content),
        })

    events.emit("stage_complete", {"stage": "WRITE FILES", "index": 3})
