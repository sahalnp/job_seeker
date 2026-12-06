"""Role-matched email templates and profile data for Muhammed Sahal."""

from dataclasses import dataclass

PROFILE = {
    "name": "Muhammed Sahal",
    "email": "npmuhammedsahal@gmail.com",
    "phone": "8921018932",
    "location": "Kannur, Kerala, India",
    "linkedin": "https://linkedin.com/in/muhammed-sahal",
    "github": "https://github.com/sahalnp",
    "portfolio": "https://sahal-porfolio.vercel.app",
}


@dataclass(frozen=True)
class RoleTemplate:
    subject: str
    intro: str
    highlights: str


TEMPLATES: dict[str, RoleTemplate] = {
    "fullstack": RoleTemplate(
        subject="Application for {role} – Muhammed Sahal (Full-Stack: Python, React/Next.js, AWS)",
        intro=(
            "I am writing to apply for the {role} position at {company}. "
            "I am a Full-Stack Engineer with 2+ years of production experience shipping features end to end—"
            "from database design and Python backends (Django, FastAPI) to React/Next.js/TypeScript frontends and AWS/Docker deployments."
        ),
        highlights=(
            "- At GINGR Technologies, built and maintained Django backends and real-time POS/analytics dashboards (25% faster dashboard response, 30% lower API latency) with JWT & RBAC.\n"
            "- Built GINGR CRM end to end using FastAPI, PostgreSQL, Next.js, WhatsApp API, and LLM integrations, deployed with Docker on AWS with S3.\n"
            "- Built CRAVIO (Django, React Native, PostgreSQL, Socket.IO) with real-time order tracking and multi-role access."
        ),
    ),
    "backend": RoleTemplate(
        subject="Application for {role} – Muhammed Sahal (Python, Django, FastAPI, PostgreSQL)",
        intro=(
            "I am excited to apply for the {role} role at {company}. "
            "I am a Python Backend & Full-Stack Engineer with 2+ years of production experience building high-performance REST APIs, "
            "real-time systems, and secure architectures using Django, FastAPI, PostgreSQL, and Docker/AWS."
        ),
        highlights=(
            "- Reduced API latency by 30% and improved dashboard response time by 25% at GINGR Technologies through query refinement and backend optimization.\n"
            "- Implemented JWT authentication and Role-Based Access Control (RBAC) across admin, manager, and staff workflows.\n"
            "- Architected FastAPI + PostgreSQL + Docker services on AWS (S3) for an AI-powered CRM handling real-time messaging."
        ),
    ),
    "frontend": RoleTemplate(
        subject="Application for {role} – Muhammed Sahal (React, Next.js, TypeScript, Tailwind CSS)",
        intro=(
            "I am writing to express my interest in the {role} position at {company}. "
            "I have 2+ years of experience building responsive, real-time web and mobile interfaces with React.js, Next.js, TypeScript, React Native, and Tailwind CSS."
        ),
        highlights=(
            "- Built the Next.js frontend and real-time dashboards for GINGR CRM, integrating live customer messaging and AI-assisted replies.\n"
            "- Developed real-time POS and KPI dashboards at GINGR Technologies, improving dashboard responsiveness by 25%.\n"
            "- Built React Native & React applications (CRAVIO, Distribution System) with Socket.IO live status updates."
        ),
    ),
    "ai": RoleTemplate(
        subject="Application for {role} – Muhammed Sahal (AI/LLM Integration & Python Backend)",
        intro=(
            "I am applying for the {role} role at {company}. "
            "I am a Full-Stack & Python Engineer with production experience integrating LLMs/ChatGPT into FastAPI and Django applications to automate workflows and customer engagement."
        ),
        highlights=(
            "- Built GINGR CRM (FastAPI, PostgreSQL, Next.js), integrating LLM-powered smart replies, conversation summarization, and automated follow-ups.\n"
            "- Integrated AI-driven status tracking and department communication workflows in a centralized campus Distribution System.\n"
            "- Experienced with end-to-end deployment using Docker, AWS, and CI/CD with GitHub Actions."
        ),
    ),
}


def infer_track(role: str, explicit_track: str = "") -> str:
    """Resolve the best matching profile track from an explicit track or role title."""
    track = (explicit_track or "").strip().lower()
    if track in TEMPLATES:
        return track

    role_lower = role.lower()
    if any(k in role_lower for k in ("ai", "llm", "ml", "genai", "automation")):
        return "ai"
    if any(k in role_lower for k in ("frontend", "front-end", "react", "next.js", "nextjs", "ui")):
        return "frontend"
    if any(k in role_lower for k in ("backend", "back-end", "django", "fastapi", "python", "api")):
        return "backend"
    return "fullstack"


def build_email_content(
    company: str,
    role: str,
    track: str = "",
    hiring_manager: str = "",
    custom_note: str = "",
) -> tuple[str, str]:
    """Return (subject, body) tailored to the target company and role."""
    resolved_track = infer_track(role, track)
    tpl = TEMPLATES[resolved_track]

    subject = tpl.subject.format(role=role, company=company)
    greeting = f"Dear {hiring_manager.strip()}," if hiring_manager.strip() else f"Dear {company} Hiring Team,"
    intro = tpl.intro.format(role=role, company=company)
    note_block = f"\n{custom_note.strip()}\n" if custom_note.strip() else ""

    body = (
        f"{greeting}\n\n"
        f"{intro}\n"
        f"{note_block}\n"
        f"Key Highlights:\n"
        f"{tpl.highlights}\n\n"
        f"I have attached my CV for your review. You can also view my work here:\n"
        f"- GitHub: {PROFILE['github']}\n"
        f"- LinkedIn: {PROFILE['linkedin']}\n"
        f"- Portfolio: {PROFILE['portfolio']}\n\n"
        f"Thank you for your time and consideration. I would welcome the opportunity to discuss how I can contribute to {company}.\n\n"
        f"Best regards,\n"
        f"{PROFILE['name']}\n"
        f"{PROFILE['phone']} | {PROFILE['email']}"
    )
    return subject, body
