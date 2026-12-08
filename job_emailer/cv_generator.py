"""Generate a tailored CV PDF matching Muhammed Sahal's exact CV layout and section order."""

from __future__ import annotations

import html
import json
import os
import platform
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import requests

BASE_CV_DATA: dict[str, Any] = {
    "name": "Muhammed Sahal",
    "contact_line": "8921018932 • npmuhammedsahal@gmail.com • Kannur, Kerala, India",
    "links_line": "linkedin.com/in/muhammed-sahal • github.com/sahalnp • sahal-porfolio.vercel.app",
    "summary": (
        "Full-stack engineer with 2+ years of production experience shipping features end to end, from database to UI, "
        "across Python backends (FastAPI, Django) and Next.js/React/TypeScript frontends. Owns deployment and production "
        "reliability: Docker, AWS, CI/CD with GitHub Actions, and monitoring. Experienced with PostgreSQL, Redis-backed "
        "task queues, and LLM integrations. Works directly with stakeholders to decide what to build, makes pragmatic "
        "architecture decisions, and mentors a junior developer."
    ),
    "experience": {
        "title": "Django Developer | GINGR Technologies",
        "dates": "Aug 2024 – Nov 2026",
        "bullets": [
            "Built and maintained Django backends and real-time POS dashboards for sales tracking, inventory monitoring, and business analytics, improving dashboard response time by 25%.",
            "Developed RESTful APIs for KPI tracking and operational reporting, reducing API latency by 30% through backend optimization and query refinement.",
            "Implemented JWT authentication and role-based access control (RBAC) to secure APIs and separate permissions across admins, managers, and staff.",
            "Supported POS systems handling 100+ daily transactions with stable performance and reliable real-time updates.",
            "Refactored existing modules for maintainability and scalability, collaborating with cross-functional teams to ship production-ready features.",
        ],
    },
    "projects": [
        {
            "name": "CRAVIO – Food Delivery App",
            "bullets": [
                "Built a Swiggy-style food ordering platform covering restaurant listings, menus, cart, order placement, and live order tracking.",
                "Implemented JWT authentication with role-based access for customers, restaurants, and delivery partners, plus real-time order status updates.",
            ],
            "tech": "Django (Python) • React Native • PostgreSQL • Socket.IO • JWT",
        },
        {
            "name": "Distribution System",
            "bullets": [
                "Built an issue reporting and task management system for campus maintenance with role-based access for students and administrators.",
                "Designed real-time status tracking and integrated AI features to improve communication between departments on a centralized platform.",
            ],
            "tech": "Django (Python) • React • React Native • PostgreSQL • Socket.IO • AI Integration • Git",
        },
        {
            "name": "GINGR CRM – AI-Powered Customer Platform",
            "bullets": [
                "Built an AI-powered CRM that manages leads, customers, and conversations in one dashboard, with WhatsApp messaging integrated so teams can chat with customers directly from the platform.",
                "Integrated ChatGPT and LLM-based features to generate smart replies, summarize conversations, and automate follow-ups, reducing manual effort for sales and support teams.",
                "Designed and deployed end to end: FastAPI + PostgreSQL backend, a Next.js frontend, and Docker-based deployment on AWS with S3 storage.",
            ],
            "tech": "FastAPI • PostgreSQL • Next.js • WhatsApp API • ChatGPT / LLM Integration • Docker • AWS (S3)",
        },
    ],
    "skills": {
        "Languages": "JavaScript (ES6+), TypeScript, Python, SQL",
        "Frontend": "React.js, Next.js, React Native, Tailwind CSS, Responsive Design, UI/UX Implementation",
        "Backend": "Django (Python), FastAPI, RESTful APIs, Socket.IO, Real-Time Communication",
        "Databases": "PostgreSQL, MySQL, Database Design & Optimization",
        "AI & Integrations": "AI Integration, Third-Party API Integration, JWT Authentication, Role-Based Access Control (RBAC)",
        "Cloud & Tools": "AWS, Docker, Vercel, Render, Git, GitHub, Postman, Figma",
    },
    "education": {
        "degree": "B.Tech in Computer Science | Albertian Institute of Science and Technology",
        "dates": "2024 – 2028",
    },
}


MERN_CV_DATA: dict[str, Any] = {
    "name": "Muhammed Sahal",
    "contact_line": "8921018932 • npmuhammedsahal@gmail.com • Kannur, Kerala, India",
    "links_line": "linkedin.com/in/muhammed-sahal • github.com/sahalnp",
    "summary": (
        "Full-stack engineer with 2+ years of production experience building and shipping MERN stack applications "
        "(MongoDB, Express.js, React, Node.js) end to end, from database to UI, with Next.js and TypeScript. "
        "Delivers real-time systems, KPI dashboards, and AI-powered CRM platforms. Owns deployment and production "
        "reliability: Docker, AWS, and monitoring. Experienced with MongoDB, PostgreSQL, and LLM integrations. "
        "Works directly with stakeholders to decide what to build and makes pragmatic architecture decisions."
    ),
    "experience": {
        "title": "MERN Stack Developer | GINGR Technologies",
        "dates": "Aug 2024 – Current",
        "bullets": [
            "Built and maintained real-time POS dashboards for sales tracking, inventory monitoring, and business analytics, improving dashboard response time by 25%.",
            "Developed RESTful APIs with Node.js and Express for KPI tracking and operational reporting, reducing API latency by 30% through query optimization.",
            "Implemented JWT authentication and role-based access control (RBAC) to secure APIs and separate permissions across admins, managers, and staff.",
            "Supported POS systems handling 100+ daily transactions with stable performance and reliable real-time updates.",
            "Refactored existing modules for maintainability and scalability, collaborating with cross-functional teams to ship production-ready features.",
        ],
    },
    "projects": [
        {
            "name": "Performance Monitoring & Analytics System",
            "bullets": [
                "Developed a backend system for staff performance and project KPI analytics with real-time visualization dashboards.",
                "Built secure role-based access for managers and employees with optimized database queries for faster report generation.",
            ],
            "tech": "Node.js • Express.js • React.js • PostgreSQL • Socket.IO • JWT",
        },
        {
            "name": "CRM with AI-Based WhatsApp & Instagram Auto-Reply",
            "bullets": [
                "Built a full-featured CRM platform to manage customer interactions across WhatsApp and Instagram from a single centralized dashboard.",
                "Integrated an AI-powered auto-reply system that responds to incoming messages based on conversation context and customer data.",
                "Implemented real-time message synchronization using Socket.IO, enabling instant updates across all connected agents.",
                "Designed role-based access control for sales agents and admins, with conversation assignment, tagging, and analytics features.",
            ],
            "tech": "Node.js • Express.js • React.js • MongoDB • WhatsApp Business API • Instagram Graph API • AI Integration • Socket.IO",
        },
        {
            "name": "Full Stack Web Platform – sahal-porfolio.vercel.app",
            "bullets": [
                "Built a complete web application end to end: Node.js + Express + MongoDB backend, a Next.js SSR frontend, and a data pipeline connecting them — designed, built, and deployed solo on AWS with Docker and S3.",
            ],
            "tech": "Node.js • Express.js • MongoDB • Next.js • Docker • AWS (S3)",
        },
    ],
    "skills": {
        "Languages": "JavaScript (ES6+), TypeScript, SQL",
        "Frontend": "React.js, Next.js, React Native, Tailwind CSS, Responsive Design, UI/UX Implementation",
        "Backend": "Node.js, Express.js, RESTful APIs, Socket.IO, Real-Time Communication",
        "Databases": "MongoDB, PostgreSQL, MySQL, Database Design & Optimization",
        "AI & Integrations": "AI Integration, Third-Party API Integration, JWT Authentication, Role-Based Access Control (RBAC)",
        "Cloud & Tools": "AWS, Docker, Vercel, Render, Git, GitHub, Postman, Figma",
    },
    "education": {
        "degree": "B.Tech in Computer Science | Albertian Institute of Science and Technology",
        "dates": "2022 – 2026",
    },
}


FORWARD_DEPLOYED_CV_DATA: dict[str, Any] = {
    "name": "Muhammed Sahal",
    "contact_line": "8921018932 • npmuhammedsahal@gmail.com • Kannur, Kerala, India (India-based, remote)",
    "links_line": "linkedin.com/in/muhammed-sahal • github.com/sahalnp • sahal-porfolio.vercel.app",
    "summary": (
        "Forward Deployed Engineer with 2+ years of hands-on production experience shipping features end to end, "
        "from database to UI, on Python backends (Django, FastAPI) with PostgreSQL and React/Next.js frontends. "
        "Delivers real-time systems, KPI dashboards, and AI-integrated platforms. Comfortable with APIs and SQL, "
        "debugging production issues, and owning deployment with Docker and AWS. Works directly with stakeholders "
        "to decide what to build."
    ),
    "experience": {
        "title": "Django Developer | GINGR Technologies",
        "dates": "Aug 2024 – Present",
        "bullets": [
            "Supported live POS systems handling 100+ daily transactions, diagnosing production issues and keeping real-time updates stable for business users.",
            "Built and maintained Django backends and real-time POS dashboards for sales tracking, inventory monitoring, and business analytics, improving dashboard response time by 25%.",
            "Developed RESTful APIs for KPI tracking and operational reporting, reducing API latency by 30% through backend optimization and query refinement.",
            "Implemented JWT authentication and role-based access control (RBAC) to secure APIs and separate permissions across admins, managers, and staff.",
            "Refactored existing modules for maintainability and scalability, working with cross-functional teams to ship production-ready features.",
        ],
    },
    "projects": BASE_CV_DATA["projects"],
    "skills": BASE_CV_DATA["skills"],
    "education": BASE_CV_DATA["education"],
}


def select_base_cv(role: str, job_description: str) -> dict[str, Any]:
    """Choose the best matching base CV (MERN, Forward Deployed, or Python/Full-Stack) for the role."""
    haystack = f"{role} {job_description}".lower()
    if any(k in haystack for k in ("forward deployed", "forward-deployed", "solutions engineer", "deployment engineer")):
        return FORWARD_DEPLOYED_CV_DATA
    if any(k in haystack for k in ("mern", "node.js", "nodejs", "express", "mongodb")):
        return MERN_CV_DATA
    return BASE_CV_DATA


def _tailor_with_openai_compatible(
    job_description: str,
    role: str,
    company: str,
    api_key: str,
    base_url: str,
    model: str,
) -> dict[str, Any] | None:
    base_cv = select_base_cv(role, job_description)
    prompt = (
        "You are tailoring a software engineer's CV to match a specific job description.\n"
        "Keep the exact JSON schema and section order provided. "
        "Reword and emphasize relevant experience bullets, project descriptions, summary, and skill ordering "
        "to align with the job description's keywords and tools, while staying grounded in the candidate's real background "
        "(do not invent fake companies or dates).\n\n"
        f"Target Role: {role} at {company}\n"
        f"Job Description:\n{job_description[:4000]}\n\n"
        f"Current CV JSON:\n{json.dumps(base_cv)}\n\n"
        "Return ONLY valid JSON matching the exact keys of Current CV JSON."
    )
    resp = requests.post(
        f"{base_url.rstrip('/')}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "response_format": {"type": "json_object"},
            "temperature": 0.3,
        },
        timeout=45,
    )
    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"]
    return json.loads(content)


def _tailor_with_gemini(job_description: str, role: str, company: str, api_key: str) -> dict[str, Any] | None:
    model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    prompt = (
        "Tailor the following CV JSON to match the target job description. "
        "Keep the exact JSON keys and section order. Emphasize matching tools, frameworks, and responsibilities "
        "while keeping companies and dates accurate.\n\n"
        f"Target Role: {role} at {company}\n"
        f"Job Description:\n{job_description[:4000]}\n\n"
        f"Current CV JSON:\n{json.dumps(BASE_CV_DATA)}\n\n"
        "Return ONLY raw JSON."
    )
    resp = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"contents": [{"parts": [{"text": prompt}]}]},
        timeout=45,
    )
    resp.raise_for_status()
    text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        return None
    return json.loads(match.group(0))


def _tailor_deterministic(job_description: str, role: str, company: str) -> dict[str, Any]:
    """Deterministic keyword-based tailoring when no LLM API key is configured."""
    data = json.loads(json.dumps(select_base_cv(role, job_description)))
    jd = f"{role} {job_description}".lower()

    if any(k in jd for k in ("ai", "llm", "chatgpt", "openai", "genai", "langchain")):
        data["summary"] = (
            f"Full-stack & AI Engineer targeting the {role} role at {company}, with 2+ years of production experience "
            "building Python backends (FastAPI, Django), LLM/ChatGPT integrations, and Next.js/React/TypeScript frontends. "
            "Experienced with PostgreSQL, Docker, AWS, and automated workflow systems."
        )
        # Move GINGR CRM (AI project) first
        data["projects"] = [data["projects"][2], data["projects"][1], data["projects"][0]]
    elif any(k in jd for k in ("frontend", "react", "next", "typescript", "tailwind")):
        data["summary"] = (
            f"Frontend & Full-Stack Engineer targeting the {role} role at {company}, with 2+ years of production experience "
            "building responsive, real-time web and mobile UIs with React.js, Next.js, TypeScript, Tailwind CSS, and React Native, "
            "backed by Python (Django, FastAPI) and PostgreSQL."
        )
    elif any(k in jd for k in ("backend", "django", "fastapi", "python", "api")):
        data["summary"] = (
            f"Python Backend & Full-Stack Engineer targeting the {role} role at {company}, with 2+ years of production experience "
            "architecting scalable RESTful APIs (Django, FastAPI), optimizing PostgreSQL queries (-30% latency), implementing "
            "JWT/RBAC security, and deploying with Docker and AWS."
        )
    return data


def _normalize_cv_data(raw: Any) -> dict[str, Any] | None:
    """Ensure LLM-returned CV JSON matches the exact schema expected by render_cv_html."""
    if not isinstance(raw, dict):
        return None
    exp = raw.get("experience")
    if isinstance(exp, list) and exp and isinstance(exp[0], dict):
        exp = exp[0]
    if not isinstance(exp, dict) or not isinstance(exp.get("bullets"), list):
        return None
    if not isinstance(raw.get("projects"), list) or not isinstance(raw.get("skills"), dict):
        return None
    if not isinstance(raw.get("education"), dict) or not isinstance(raw.get("summary"), str):
        return None
    normalized = dict(BASE_CV_DATA)
    normalized.update(raw)
    normalized["experience"] = exp
    return normalized


def tailor_cv_data(job_description: str, role: str, company: str) -> dict[str, Any]:
    """Tailor CV content using Groq (Llama), xAI (Grok), OpenAI, Gemini, or deterministic fallback."""
    generic_key = os.environ.get("API_KEY", "").strip()
    groq_key = os.environ.get("GROQ_API_KEY", "").strip() or (generic_key if generic_key.startswith("gsk_") else "")
    xai_key = os.environ.get("XAI_API_KEY", "").strip() or (generic_key if generic_key.startswith("xai-") else "")
    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()

    providers = [
        (groq_key, "https://api.groq.com/openai/v1", os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")),
        (xai_key, "https://api.x.ai/v1", os.environ.get("XAI_MODEL", "grok-3-mini")),
        (openai_key, "https://api.openai.com/v1", os.environ.get("OPENAI_MODEL", "gpt-4o-mini")),
    ]
    for api_key, base_url, model in providers:
        if not api_key:
            continue
        try:
            result = _normalize_cv_data(
                _tailor_with_openai_compatible(job_description, role, company, api_key, base_url, model)
            )
            if result:
                return result
        except Exception:
            pass

    if gemini_key:
        try:
            result = _normalize_cv_data(_tailor_with_gemini(job_description, role, company, gemini_key))
            if result:
                return result
        except Exception:
            pass

    return _tailor_deterministic(job_description, role, company)


def render_cv_html(data: dict[str, Any]) -> str:
    """Render CV data into HTML matching the original 1-page CV layout and order."""
    esc = html.escape
    exp = data["experience"]
    exp_bullets = "\n".join(f"<li>{esc(b)}</li>" for b in exp["bullets"])

    projects_html = []
    for proj in data["projects"]:
        p_bullets = "\n".join(f"<li>{esc(b)}</li>" for b in proj["bullets"])
        projects_html.append(
            f"""
            <div class="block">
              <div class="item-title">{esc(proj['name'])}</div>
              <ul>{p_bullets}</ul>
              <div class="tech"><em>Tech Stack: {esc(proj['tech'])}</em></div>
            </div>
            """
        )

    skills_html = "\n".join(
        f"<div><strong>{esc(k)}:</strong> {esc(v)}</div>" for k, v in data["skills"].items()
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  @page {{ size: A4; margin: 0; }}
  body {{ font-family: Arial, Helvetica, sans-serif; color: #111; font-size: 9.4pt; line-height: 1.32; margin: 0; padding: 11mm 13mm; }}
  .header {{ text-align: center; margin-bottom: 8px; }}
  .name {{ font-size: 20pt; font-weight: 700; margin-bottom: 2px; }}
  .contact {{ font-size: 8.8pt; color: #222; }}
  h2 {{ font-size: 10.5pt; font-weight: 700; text-transform: uppercase; border-bottom: 1px solid #222; padding-bottom: 2px; margin: 9px 0 5px; }}
  .row-header {{ display: flex; justify-content: space-between; font-weight: 700; margin-bottom: 3px; }}
  .item-title {{ font-weight: 700; margin-top: 4px; }}
  ul {{ margin: 2px 0 4px 16px; padding: 0; }}
  li {{ margin-bottom: 2px; }}
  .tech {{ font-size: 8.8pt; margin-bottom: 4px; }}
  .skills div {{ margin-bottom: 2px; }}
</style>
</head>
<body>
  <div class="header">
    <div class="name">{esc(data['name'])}</div>
    <div class="contact">{esc(data['contact_line'])}</div>
    <div class="contact">{esc(data['links_line'])}</div>
  </div>

  <h2>Professional Summary</h2>
  <div>{esc(data['summary'])}</div>

  <h2>Experience</h2>
  <div class="row-header">
    <span>{esc(exp['title'])}</span>
    <span>{esc(exp['dates'])}</span>
  </div>
  <ul>{exp_bullets}</ul>

  <h2>Projects</h2>
  {''.join(projects_html)}

  <h2>Technical Skills</h2>
  <div class="skills">{skills_html}</div>

  <h2>Education</h2>
  <div class="row-header">
    <span>{esc(data['education']['degree'])}</span>
    <span>{esc(data['education']['dates'])}</span>
  </div>
</body>
</html>
"""


def find_browser() -> str | None:
    """Locate Chrome/Chromium/Edge across Linux, macOS, and Windows."""
    custom = os.environ.get("CHROME_PATH", "").strip()
    if custom and Path(custom).exists():
        return custom

    for name in ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge"):
        found = shutil.which(name)
        if found:
            return found

    system = platform.system()
    candidates: list[Path] = []
    if system == "Darwin":
        candidates = [
            Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
            Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
        ]
    elif system == "Windows":
        local_app = Path(os.environ.get("LOCALAPPDATA", ""))
        candidates = [
            Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
            Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
            local_app / "Google/Chrome/Application/chrome.exe",
            Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        ]

    for path in candidates:
        if path.exists():
            return str(path)
    return None


def html_to_pdf(html_content: str, output_pdf: Path) -> Path:
    """Convert HTML string to PDF using headless Chrome/Chromium."""
    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    html_path = output_pdf.with_suffix(".html")
    html_path.write_text(html_content, encoding="utf-8")

    browser = find_browser()
    if not browser:
        raise RuntimeError("No headless Chrome/Chromium/Edge binary found for PDF generation (set CHROME_PATH in .env).")

    subprocess.run(
        [
            browser,
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--no-pdf-header-footer",
            "--print-to-pdf-no-header",
            f"--print-to-pdf={output_pdf}",
            html_path.resolve().as_uri(),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    html_path.unlink(missing_ok=True)
    return output_pdf


def generate_tailored_cv(job_description: str, role: str, company: str, output_dir: Path) -> Path:
    """Generate a tailored CV PDF for the target job and return its path."""
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", f"{company}_{role}").strip("_").lower()[:60]
    output_pdf = output_dir / f"Muhammed_Sahal_CV_{slug}.pdf"
    data = tailor_cv_data(job_description=job_description, role=role, company=company)
    html_content = render_cv_html(data)
    return html_to_pdf(html_content, output_pdf)
