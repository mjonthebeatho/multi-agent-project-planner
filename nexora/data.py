"""Static UI content. ORBIT_* is the example plan used ONLY by the dev-only demo mode
(NEXORA_BACKEND=demo); nothing here is shown to normal users."""
from __future__ import annotations

from datetime import date

WORKSPACE_NAME = "Personal workspace"

# The Figma prototype is a snapshot taken on this day.
DEMO_TODAY = date(2026, 11, 25)
DEMO_START = date(2026, 11, 9)

ORBIT_BRIEF = {
    "title": "Orbit — Team Knowledge Hub",
    "description": (
        "Build a searchable knowledge hub for small, remote software teams.\n\n"
        "Members can create workspaces, write and organize articles, and find "
        "answers with AI-powered semantic search. Include role-based access, "
        "article version history, and a shared team dashboard.\n\n"
        "The MVP should support teams of up to 50 people and launch in 6 weeks."
    ),
    "project_type": "Web application",
}

PROJECT_TYPES = ["Web application", "Mobile app", "API / Backend"]

AI_TEAM = [
    {"num": "01", "name": "Software Architect", "role": "System design & technical strategy", "tone": "purple"},
    {"num": "02", "name": "Project Manager", "role": "Task planning & delivery timelines", "tone": "blue"},
]

ORBIT_PLAN = {
    "title": "Orbit — Team Knowledge Hub",
    "tagline": "A single home for team knowledge.",
    "summary": "A searchable, AI-powered workspace for remote software teams of up to 50 people.",
    "objectives": ["Faster answers", "Organized team knowledge", "Secure collaboration"],
    "tech_stack": [
        {"name": "Next.js 15", "role": "Frontend"},
        {"name": "FastAPI", "role": "Backend"},
        {"name": "PostgreSQL", "role": "Data + pgvector"},
        {"name": "OpenAI", "role": "Embeddings"},
        {"name": "Vercel + Render", "role": "Deployment"},
    ],
    "architecture_style": "Modular monolith",
    "architecture": [
        {"name": "Web client", "detail": "Next.js / React"},
        {"name": "API layer", "detail": "FastAPI / REST"},
        {"name": "Data layer", "detail": "Postgres / pgvector"},
        {"name": "Auth & roles", "detail": "JWT / RBAC"},
        {"name": "AI retrieval", "detail": "Semantic search"},
        {"name": "Article storage", "detail": "Versioned documents"},
    ],
    "schema": [
        {"entity": "Users", "fields": "id · email · name"},
        {"entity": "Workspaces", "fields": "id · name · owner_id → Users"},
        {"entity": "Memberships", "fields": "user_id → Users · workspace_id · role"},
        {"entity": "Articles", "fields": "id · workspace_id · author_id · embedding"},
        {"entity": "Article_versions", "fields": "id · article_id → Articles · content · version"},
    ],
    "weeks": 6,
    "modules": [
        {"name": "Identity & access",
         "summary": ["Set up auth · Create workspace", "Invite members · Enforce roles"],
         "start_week": 1, "end_week": 1, "tasks": 4, "done": 4},
        {"name": "Knowledge workspace",
         "summary": ["Article CRUD · Folder structure", "Rich editor · Version history"],
         "start_week": 2, "end_week": 3, "tasks": 4, "done": 4},
        {"name": "AI-powered search",
         "summary": ["Chunk content · Create embeddings", "Vector retrieval · Search interface"],
         "start_week": 3, "end_week": 4, "tasks": 4, "done": 1},
        {"name": "Team dashboard",
         "summary": ["Activity feed · Usage metrics", "Recent articles · Member overview"],
         "start_week": 4, "end_week": 5, "tasks": 4, "done": 0},
        {"name": "Quality & security",
         "summary": ["Unit tests · Integration tests", "RBAC audit · Search relevance QA"],
         "start_week": 5, "end_week": 5, "tasks": 4, "done": 0},
        {"name": "Launch & delivery",
         "summary": ["CI/CD pipeline · Deploy services", "Onboarding docs · Release review"],
         "start_week": 6, "end_week": 6, "tasks": 4, "done": 0},
    ],
    "milestones": [
        {"name": "Foundation ready", "module_index": 0},
        {"name": "Core workspace", "module_index": 1},
        {"name": "MVP launch", "module_index": 5},
    ],
    "source": "demo",
    "snapshot": True,  # pristine Figma example: fixed dates and progress
}
