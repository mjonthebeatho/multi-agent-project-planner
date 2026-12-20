"""
Turns the two agents' output into the structured *plan dict* the UI consumes.

* The Architect writes markdown, so it is parsed here (best effort, tolerant of
  the different list / table styles a small model produces).
* The Project Manager already works with structured data internally
  (see ``agents.project_manager.build_project_plan``), so nothing is re-parsed
  from its markdown - that would only lose information.

Nothing here calls a model and nothing here invents content: if the Architect
did not provide something, the field is left empty and the UI says so.
"""

from __future__ import annotations

import re

from services.parsing import (
    ARCHITECT_SECTIONS,
    _HEADER_CELLS,
    _plain,
    _short,
    extract_items,
    split_sections,
)

_BULLET = re.compile(r"^(?:[-*+\u2022]|\d+[.)])\s+(.*)$")
_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_NOT_FIELDS = {
    "table", "tables", "collection", "primary", "foreign", "key", "keys",
    "int", "integer", "varchar", "text", "string", "boolean", "bool",
    "timestamp", "datetime", "date", "uuid", "float", "decimal", "not",
    "null", "unique", "index", "indexes", "fields", "columns", "has",
    "with", "and", "the", "a", "an", "of", "for", "each", "stores",
    "contains", "includes", "relationship", "relationships",
}


# --------------------------------------------------
# SMALL TEXT HELPERS
# --------------------------------------------------

def _clip(text: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:-") + "\u2026"


def _sentences(text: str) -> list:
    text = re.sub(r"\s+", " ", _plain(text)).strip()
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def bullet_lines(section: str, limit: int = 12) -> list:
    """Plain-text bullets (or numbered items) of a section."""

    items = []
    for line in (section or "").splitlines():
        match = _BULLET.match(line.strip())
        if match:
            text = _plain(match.group(1))
            if len(text) >= 3:
                items.append(text)
    if not items:  # a short paragraph instead of a list
        items = [s for s in _sentences(section) if len(s) >= 8]
    return items[:limit]


# --------------------------------------------------
# ARCHITECT PARSING
# --------------------------------------------------

def parse_stack(section: str) -> list:
    """[(component, technology)] from a table or 'Component: Tech' bullets."""

    pairs = []
    for line in (section or "").splitlines():
        stripped = line.strip()
        if stripped.startswith("|"):
            if re.match(r"^\|?[\s:\-|]+\|?$", stripped):
                continue
            cells = [_plain(c) for c in stripped.strip("|").split("|")]
            if (len(cells) >= 2 and cells[0] and cells[1]
                    and cells[0].lower() not in _HEADER_CELLS):
                pairs.append((cells[0], cells[1]))
        else:
            match = re.match(
                r"^(?:[-*+\u2022]|\d+[.)])\s+\**([^:*]{2,30})\**\s*:\s*\**(.+)$",
                stripped)
            if match:
                pairs.append((_plain(match.group(1)), _plain(match.group(2))))

    cleaned = []
    for component, tech in pairs:
        tech = re.split(r"\s[-\u2013\u2014]\s|\s\(|:", tech)[0].strip(" .,;")
        if tech:
            cleaned.append((_clip(component, 30), _clip(tech, 40)))
    return cleaned[:6]


_STYLES = [
    (r"modular monolith", "Modular monolith"),
    (r"monolith", "Monolithic"),
    (r"micro-?services?", "Microservices"),
    (r"serverless", "Serverless"),
    (r"client[- ]server", "Client\u2013server"),
    (r"\bMVC\b", "MVC"),
    (r"layered|three[- ]tier|3[- ]tier|n[- ]tier", "Layered"),
]


def detect_style(text: str) -> str:
    for pattern, label in _STYLES:
        if re.search(pattern, text or "", re.IGNORECASE):
            return label
    return ""


def _field_tokens(chunk: str) -> list:
    fields = []
    for piece in re.split(r",|;|\u00b7|\|", chunk):
        words = re.sub(r"[*`]", "", piece).strip().split()
        if not words:
            continue
        token = words[0].strip("()[]:.-")
        if _IDENT.match(token) and token.lower() not in _NOT_FIELDS:
            fields.append(token)
    return fields


def _find_fields(lines: list, name: str, other_names: list) -> list:
    pattern = re.compile(r"\b" + re.escape(name) + r"\b", re.IGNORECASE)
    start = next((i for i, l in enumerate(lines) if pattern.search(l)), None)
    if start is None:
        return []

    first = lines[start].strip()

    # | users | id, email |
    if first.startswith("|"):
        cells = [_plain(c) for c in first.strip("|").split("|")]
        if len(cells) >= 2:
            tokens = _field_tokens(cells[1])
            if tokens:
                return tokens

    plain = _plain(first)
    after = pattern.split(plain, maxsplit=1)[-1]
    inline = re.search(r"\(([^)]*)\)", after) or re.search(r":\s*(.+)$", after)
    if inline:
        tokens = _field_tokens(inline.group(1))
        if tokens:
            return tokens

    # Fields listed as bullets under the entity heading.
    others = [re.compile(r"\b" + re.escape(o) + r"\b", re.IGNORECASE)
              for o in other_names if o.lower() != name.lower()]
    tokens = []
    for line in lines[start + 1:]:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#") or any(o.search(_plain(stripped))
                                           and re.search(r"table|collection|^#|^\*\*",
                                                         stripped, re.I)
                                           for o in others):
            break
        match = _BULLET.match(stripped)
        if match:
            tokens += _field_tokens(match.group(1).split(":")[0] + ",")
    return tokens


def parse_schema(section: str) -> list:
    names = extract_items(section, "entities", 8)
    lines = (section or "").splitlines()
    schema = []
    for name in names:
        fields = _find_fields(lines, name, names)
        schema.append({
            "entity": name,
            "fields": " \u00b7 ".join(dict.fromkeys(fields[:6])) or "\u2014",
        })
    return schema


def parse_modules(section: str) -> list:
    """[{name, description}] of the Architect's software modules."""

    names = extract_items(section, "list", 8)
    lines = [l.strip() for l in (section or "").splitlines()]
    modules = []
    for name in names:
        description = ""
        for line in lines:
            bullet = _BULLET.match(line)
            text = _plain(bullet.group(1)) if bullet else _plain(line)
            if text.lower().startswith(name.lower()):
                rest = text[len(name):].lstrip(" :-\u2013\u2014)(").strip()
                description = _clip(rest, 90)
                break
        modules.append({"name": name, "description": description})
    return modules


def parse_architecture(architecture: str) -> dict:
    """Structured view of the Architect's markdown. Missing parts stay empty."""

    sections = split_sections(architecture, ARCHITECT_SECTIONS)

    overview = _sentences(sections.get("project overview", ""))
    functional = bullet_lines(sections.get("functional requirements", ""))
    non_functional = bullet_lines(
        sections.get("non-functional requirements", ""))
    stack = parse_stack(sections.get("recommended technology stack", ""))
    modules = parse_modules(sections.get("main software modules", ""))
    schema = parse_schema(sections.get("database design", ""))

    return {
        "overview": overview,
        "functional": functional,
        "non_functional": non_functional,
        "stack": stack,
        "style": detect_style(
            sections.get("system architecture", "") or architecture),
        "modules": modules,
        "schema": schema,
        "endpoints": extract_items(
            sections.get("api design", ""), "endpoints", 12),
    }


def architecture_boxes(parsed: dict) -> list:
    """Up to six {name, detail} boxes for the architecture diagram."""

    boxes = [
        {"name": component, "detail": tech}
        for component, tech in parsed["stack"]
    ]
    for module in parsed["modules"]:
        boxes.append({
            "name": module["name"],
            "detail": module["description"] or "Software module",
        })
    return boxes[:6]


def architect_payload(architecture: str, duration_weeks: int) -> dict:
    """What the workspace shows when the Architect has finished."""

    parsed = parse_architecture(architecture)
    return {
        "architecture_style": parsed["style"],
        "architecture": architecture_boxes(parsed),
        "tech_stack": [{"name": t, "role": c} for c, t in parsed["stack"]],
        "schema": parsed["schema"],
        "modules": parsed["modules"],
        "weeks": duration_weeks,
        "task_count": None,  # unknown until the Project Manager has planned
        "markdown": architecture,
    }


# --------------------------------------------------
# PLAN ASSEMBLY
# --------------------------------------------------

def _phase_modules(phases: list, weekly: list) -> list:
    """One roadmap row per development phase, with its real task counts."""

    rows = []
    for phase in phases:
        first, last = phase["weeks"][0], phase["weeks"][-1]
        tasks = [
            t["text"] for w in weekly if first <= w["week"] <= last
            for t in w["tasks"]
        ]
        short = [_clip(t, 44) for t in tasks]
        rows.append({
            "name": phase["name"],
            "summary": [
                " \u00b7 ".join(short[:2]),
                " \u00b7 ".join(short[2:4]),
            ],
            "start_week": first,
            "end_week": last,
            "tasks": len(tasks),
            "done": 0,
        })
    return rows


def _milestones(modules: list) -> list:
    if not modules:
        return []
    last = len(modules) - 1
    wanted = [(0, "Foundation ready")]
    if last >= 2:
        mid = last - 1
        wanted.append((mid, "Core features ready"))
    if last >= 1:
        wanted.append((last, "Project launch"))
    else:
        wanted = [(0, "Project launch")]
    return [{"name": n, "module_index": i} for i, n in wanted]


def validation_summary(issues: list, repairs: list, weekly: list,
                       risks_fallback: bool) -> dict:
    """Transparent report of validation problems and fallback usage."""

    total = sum(len(w["tasks"]) for w in weekly)
    fb_tasks = sum(
        1 for w in weekly for t in w["tasks"] if t["source"] == "fallback")
    fb_outcomes = sum(1 for w in weekly if w["outcome_source"] == "fallback")
    notes = []

    if total and fb_tasks / total > 0.5:
        notes.append(
            f"{fb_tasks} of {total} task descriptions could not be written "
            f"by the model and use the Architect-derived wording. The "
            f"structure, week numbers and member assignments are unaffected, "
            f"but a larger model (set NEXORA_MODEL) will give richer text."
        )
    elif fb_tasks:
        notes.append(
            f"{fb_tasks} of {total} task descriptions use Architect-derived "
            f"wording because the model's answer was unusable."
        )

    return {
        "success": not issues,
        "issues": list(issues),
        "repairs": list(repairs),
        "notes": notes,
        "total_tasks": total,
        "fallback_tasks": fb_tasks,
        "fallback_outcomes": fb_outcomes,
        "fallback_risks": risks_fallback,
    }


def build_plan(spec: dict, architecture: str, pm: dict, issues: list) -> dict:
    """
    Assemble the plan dict (the shape of ``data.ORBIT_PLAN`` plus extra keys).

    spec: {title, description, project_type, team_size, duration_weeks,
           skill_level}
    pm:   the dict returned by ``project_manager.build_project_plan``
    """

    parsed = parse_architecture(architecture)
    roles = pm["roles"]

    weekly = []
    for week in pm["weeks"]:
        tasks = [
            {
                "text": text,
                "member": member,
                "role": roles[member],
                "source": week["sources"][i],
            }
            for i, (text, member) in enumerate(week["tasks"])
        ]
        weekly.append({
            "week": week["week"],
            "phase": week["phase"],
            "tasks": tasks,
            "members": sorted({t["member"] for t in tasks}),
            "outcome": week["outcome"],
            "outcome_source": week["outcome_source"],
        })

    team = []
    for member in range(1, spec["team_size"] + 1):
        own = [
            {"week": w["week"], "phase": w["phase"], "text": t["text"],
             "source": t["source"]}
            for w in weekly for t in w["tasks"] if t["member"] == member
        ]
        team.append({"member": member, "role": roles[member],
                     "tasks": own, "task_count": len(own)})

    modules = _phase_modules(pm["phases"], weekly)

    sentences = parsed["overview"]
    features = extract_items(
        split_sections(architecture, ARCHITECT_SECTIONS).get(
            "functional requirements", ""), "list", 3)

    risks = [{"risk": r, "solution": s} for r, s in pm["risks"]]
    risks_fallback = any(x.startswith("Risks section")
                         for x in pm["repairs"])

    plan = {
        "title": spec["title"],
        "tagline": _clip(sentences[0], 110) if sentences else spec["title"],
        "summary": _clip(" ".join(sentences[:2]), 240) if sentences else "",
        "objectives": [_clip(f, 32) for f in features],
        "tech_stack": [{"name": t, "role": c} for c, t in parsed["stack"]],
        "architecture_style": parsed["style"],
        "architecture": architecture_boxes(parsed),
        "schema": parsed["schema"],
        "weeks": spec["duration_weeks"],
        "modules": modules,
        "milestones": _milestones(modules),
        # ---- extra, richer data shown by the plan page ----
        "team_size": spec["team_size"],
        "skill_level": spec["skill_level"],
        "project_type": spec["project_type"],
        "requirements": {
            "functional": parsed["functional"],
            "non_functional": parsed["non_functional"],
        },
        "software_modules": parsed["modules"],
        "endpoints": parsed["endpoints"],
        "phases": [
            {"name": p["name"], "start_week": p["weeks"][0],
             "end_week": p["weeks"][-1]} for p in pm["phases"]
        ],
        "weekly": weekly,
        "team": team,
        "dependencies": [re.sub(r"^-\s*", "", d) for d in
                         _dependencies(pm)],
        "deliverables": [re.sub(r"^-\s*", "", d) for d in
                         _deliverables(pm)],
        "risks": risks,
        "validation": validation_summary(
            issues, pm["repairs"], weekly, risks_fallback),
        "markdown": {"architecture": architecture,
                     "project_plan": pm["markdown"]},
        "source": "live",
        "snapshot": False,
    }
    return plan


def _dependencies(pm: dict) -> list:
    from agents.project_manager import build_dependencies
    return build_dependencies(pm["digest"], pm["phases"])


def _deliverables(pm: dict) -> list:
    from agents.project_manager import build_deliverables
    return build_deliverables(pm["digest"])


def plan_to_markdown(plan: dict) -> str:
    """Downloadable blueprint (same layout as the original backend app)."""

    md = plan.get("markdown", {})
    out = [
        "# NEXORA AI - Project Blueprint\n",
        f"## Project\n{plan['title']}\n",
        f"## Software Architecture\n{md.get('architecture', '')}\n",
        f"## Project Roadmap\n{md.get('project_plan', '')}\n",
    ]
    val = plan.get("validation", {})
    if val.get("issues"):
        out.append("## Validation Warnings\n"
                   + "\n".join(f"- {w}" for w in val["issues"]) + "\n")
    if val.get("notes"):
        out.append("## Notes\n"
                   + "\n".join(f"- {n}" for n in val["notes"]) + "\n")
    if val.get("repairs"):
        out.append("## Fallbacks Used\n"
                   + "\n".join(f"- {r}" for r in val["repairs"]) + "\n")
    return "\n".join(out)
