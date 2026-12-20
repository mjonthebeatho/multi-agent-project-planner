"""
Deterministic text helpers shared by the Project Manager agent and the validator.

Nothing in this module calls a model. It only reads, splits and describes text,
so it is fast, predictable and easy to test.
"""

import re
from collections import OrderedDict


# --------------------------------------------------
# SECTION DEFINITIONS
# --------------------------------------------------

# (canonical key, accepted heading prefixes - all lowercase)
ARCHITECT_SECTIONS = [
    ("project overview", ["project overview"]),
    ("functional requirements", ["functional requirements"]),
    ("non-functional requirements", [
        "non-functional requirements",
        "non functional requirements",
        "nonfunctional requirements",
    ]),
    ("recommended technology stack", [
        "recommended technology stack",
        "technology stack",
        "tech stack",
    ]),
    ("system architecture", ["system architecture"]),
    ("main software modules", [
        "main software modules",
        "software modules",
        "main modules",
    ]),
    ("database design", ["database design"]),
    ("api design", ["api design"]),
    ("security design", ["security design"]),
    ("technical challenges and solutions", ["technical challenges"]),
    ("development recommendations", ["development recommendations"]),
]

PLAN_SECTIONS = [
    ("project summary", ["project summary"]),
    ("development phases", ["development phases"]),
    ("weekly timeline", ["weekly timeline"]),
    ("task distribution", ["task distribution"]),
    ("task dependencies", ["task dependencies"]),
    ("expected deliverables", ["expected deliverables"]),
    ("project risks and solutions", [
        "project risks",
        "risks and solutions",
    ]),
    ("testing and deployment plan", [
        "testing and deployment",
    ]),
]


# --------------------------------------------------
# SECTION SPLITTING
# --------------------------------------------------

def _clean_heading(line: str) -> str:
    text = re.sub(r"[#*_`>]", " ", line)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"^\d+\s*[.)]?\s*", "", text)
    return text.lower().rstrip(":").strip()


def detect_heading(line: str, sections):
    """Return the canonical section key if this line is a section heading."""

    raw = line.strip()

    if not raw or len(raw) > 100:
        return None

    cleaned = _clean_heading(raw)

    styled = (
        raw.startswith("#")
        or raw.startswith("**")
        or bool(re.match(r"^\d+\s*[.)]", raw))
    )

    for key, aliases in sections:
        for alias in aliases:
            if cleaned.startswith(alias) and (styled or cleaned == alias):
                return key

    return None


def split_sections(text: str, sections) -> "OrderedDict[str, str]":
    """
    Split text into {canonical key: body}.

    Tolerates '# 3. Weekly Timeline', '**3. Weekly Timeline**',
    '3) Weekly Timeline (Weeks 1-8)' and similar variations.
    """

    result = OrderedDict()
    seen = set()
    current = None
    buffer = []

    for line in (text or "").splitlines():
        key = detect_heading(line, sections)

        if key and key not in seen:
            if current is not None:
                result[current] = "\n".join(buffer).strip()
            seen.add(key)
            current = key
            buffer = []
        elif current is not None:
            buffer.append(line)

    if current is not None:
        result[current] = "\n".join(buffer).strip()

    return result


def missing_sections(text: str, sections) -> list:
    """Canonical keys of sections that are absent or have an empty body."""

    found = split_sections(text, sections)

    return [
        key for key, _ in sections
        if not found.get(key, "").strip()
    ]


def extract_timeline(project_plan: str):
    """Return the body of the Weekly Timeline section, or None."""

    sections = split_sections(project_plan, PLAN_SECTIONS)
    return sections.get("weekly timeline")


# --------------------------------------------------
# WEEKLY TIMELINE PARSING
# --------------------------------------------------

_WEEK_HEADER = re.compile(
    r"^[\s#*_>\-+]*week\s+(\d+)\s*(?:[:.\-\u2013\u2014)(]|$)",
    re.IGNORECASE,
)

_FIELD = re.compile(
    r"^\s*(?:[-+]\s*)?"
    r"(tasks?|responsible members?|responsible|assigned members?|"
    r"expected outcomes?|outcomes?)\s*:\s*(.*)$",
    re.IGNORECASE,
)


def parse_timeline(timeline: str) -> list:
    """
    Parse a weekly timeline into a list of dicts:
    {"week": int, "tasks": [str], "members": set[int], "outcome": str}
    """

    weeks = []
    current_week = None
    current_field = None

    for raw_line in (timeline or "").splitlines():

        header = _WEEK_HEADER.match(raw_line)

        if header:
            current_week = {
                "week": int(header.group(1)),
                "tasks": [],
                "members_text": [],
                "outcome_text": [],
            }
            weeks.append(current_week)
            current_field = None
            continue

        if current_week is None:
            continue

        line = re.sub(r"[*#`]", "", raw_line).rstrip()

        field = _FIELD.match(line)

        if field:
            name = field.group(1).lower()

            if name.startswith("task"):
                current_field = "tasks"
            elif name.startswith(("responsible", "assigned")):
                current_field = "members_text"
            else:
                current_field = "outcome_text"

            rest = field.group(2).strip()

            if rest:
                current_week[current_field].append(rest)

            continue

        if current_field and line.strip():
            current_week[current_field].append(line.strip())

    parsed = []

    for week in weeks:
        tasks = [
            re.sub(r"^(?:[-+\u2022]|\d+[.)])\s*", "", item).strip()
            for item in week["tasks"]
        ]
        tasks = [task for task in tasks if task]

        members = {
            int(number)
            for number in re.findall(
                r"\bMember\s+(\d+)\b",
                " ".join(week["members_text"]),
                re.IGNORECASE,
            )
        }

        parsed.append({
            "week": week["week"],
            "tasks": tasks,
            "members": members,
            "outcome": " ".join(week["outcome_text"]).strip(),
        })

    return parsed


def normalize_task(text: str) -> str:
    """Normalised form of a task, used to detect repeated tasks."""

    text = re.sub(r"\(?\bMembers?\s+\d+[^)]*\)?", " ", text, flags=re.I)
    text = re.sub(r"[^a-z0-9]+", " ", text.lower())
    return text.strip()


# --------------------------------------------------
# ARCHITECTURE DIGEST (items the Project Manager plans around)
# --------------------------------------------------

_ENDPOINT = re.compile(
    r"\b(GET|POST|PUT|PATCH|DELETE)\b[\s`*|:]*?(/[A-Za-z0-9_\-./{}:<>?=&]*)"
)

_FIELD_WORDS = re.compile(
    r"\b(int|integer|varchar|text|string|boolean|bool|timestamp|datetime|"
    r"date|uuid|float|decimal|primary key|foreign key|pk|fk|not null|"
    r"unique|auto[- ]?increment)\b",
    re.IGNORECASE,
)

_HEADER_CELLS = {
    "component", "method", "endpoint", "field", "fields", "column",
    "columns", "name", "technology", "selected technology", "table",
    "entity", "module", "purpose", "description", "http method", "url",
    "feature", "requirement", "type", "reason",
}

_ENTITY_STOP = {
    "database", "each", "this", "that", "the", "a", "an", "same",
    "following", "above", "below", "main", "primary", "foreign",
}


def _plain(text: str) -> str:
    text = re.sub(r"\[(.*?)\]\(.*?\)", r"\1", text)
    return re.sub(r"[*`]", "", text).strip()


def _short(text: str, limit: int = 70) -> str:
    text = _plain(text)
    text = re.sub(r"^\d+\s*[.)]\s*", "", text)
    text = re.split(r"\s[-\u2013\u2014]\s|:|\(|\s\|", text)[0]
    text = text.strip(" .,;-")

    if len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0]

    return text


_SHALL = re.compile(
    r"^(?:the\s+)?(?:system|application|app|platform|website|users?)\s+"
    r"(?:shall|must|should|will|can|could)\s+"
    r"(?:(?:allow|enable|let|provide|support)\s+)?"
    r"(?:users?\s+to\s+)?",
    re.IGNORECASE,
)


def clean_feature(text: str) -> str:
    """'The system shall allow users to create tasks' -> 'create tasks'."""

    cleaned = _SHALL.sub("", text.strip()).strip(" .")
    return cleaned or text.strip(" .")


def _dedupe(values):
    seen = set()
    output = []

    for value in values:
        key = value.lower()
        if key and key not in seen:
            seen.add(key)
            output.append(value)

    return output


def _valid_item(text: str) -> bool:
    return (
        len(text) >= 3
        and bool(re.search(r"[A-Za-z]", text))
        and text.lower() not in _HEADER_CELLS
    )


def extract_items(section: str, kind: str = "list", limit: int = 12) -> list:
    """
    Pull short item names (features, modules, tables, endpoints)
    out of an Architect section, whatever list style the model used.

    kind: "list" | "entities" | "endpoints"
    """

    if not section:
        return []

    if kind == "endpoints":
        found = []
        for match in _ENDPOINT.finditer(section):
            path = match.group(2).rstrip(".,;:)")
            found.append(f"{match.group(1)} {path}")
        return _dedupe(found)[:limit]

    lines = [line for line in section.splitlines() if line.strip()]

    # Database entities: prefer explicit "<name> table / collection".
    if kind == "entities":
        named = []

        for line in lines:
            plain = _plain(line)

            if re.search(
                r"\b(foreign key|references|belongs to|linked to|related to)\b",
                plain,
                re.IGNORECASE,
            ):
                continue

            for match in re.finditer(
                r"([A-Za-z_][A-Za-z0-9_ ]{1,30}?)\s+(?:table|collection)s?\b",
                plain,
                re.IGNORECASE,
            ):
                words = match.group(1).strip(" #-").split()
                words = [
                    w for w in words
                    if w.lower() not in _ENTITY_STOP and w.lower() != "and"
                ]
                name = " ".join(words[-3:])

                if _valid_item(name):
                    named.append(name)

        named = _dedupe(named)

        if named:
            return named[:limit]

    entries = []

    for line in lines:

        if re.match(r"^\s*\|?[\s:\-|]+\|?\s*$", line):
            continue

        stripped = line.strip()
        indent = len(line) - len(line.lstrip())
        text = None

        if stripped.startswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            text = cells[0] if cells else None
            indent = 0
        else:
            bullet = re.match(r"^(?:[-*+\u2022]|\d+[.)])\s+(.*)$", stripped)
            heading = re.match(r"^#{2,6}\s+(.*)$", stripped)

            if bullet:
                text = bullet.group(1)
            elif heading:
                text = heading.group(1)
                indent = 0

        if not text:
            continue

        if kind == "entities" and _FIELD_WORDS.search(line):
            continue

        item = _short(text)

        if _valid_item(item):
            entries.append((indent, item))

    if not entries:
        return []

    top_indent = min(indent for indent, _ in entries)

    return _dedupe(
        item for indent, item in entries if indent == top_indent
    )[:limit]


def extract_stack_line(architecture: str, limit: int = 260) -> str:
    """One-line summary of the Architect's chosen technologies."""

    sections = split_sections(architecture, ARCHITECT_SECTIONS)
    section = sections.get("recommended technology stack", "")

    pairs = []

    for line in section.splitlines():
        stripped = line.strip()

        if stripped.startswith("|"):
            if re.match(r"^\|?[\s:\-|]+\|?$", stripped):
                continue

            cells = [_plain(c) for c in stripped.strip("|").split("|")]

            if (
                len(cells) >= 2
                and cells[0]
                and cells[1]
                and cells[0].lower() not in _HEADER_CELLS
            ):
                pairs.append(f"{cells[0]}: {cells[1][:40]}")
        else:
            match = re.match(
                r"^(?:[-*+\u2022]|\d+[.)])\s+\**([^:*]{2,30})\**\s*:\s*\**(.+)$",
                stripped,
            )

            if match:
                pairs.append(
                    f"{_plain(match.group(1))}: {_plain(match.group(2))[:40]}"
                )

    if pairs:
        return "; ".join(pairs[:7])[:limit]

    technologies = sorted(find_technologies(section or architecture))
    return ", ".join(technologies)[:limit]


def has_auth(architecture: str) -> bool:
    return bool(re.search(
        r"\b(authenticat|authoriz|login|log in|sign in|password|jwt|oauth)",
        architecture or "",
        re.IGNORECASE,
    ))


# --------------------------------------------------
# TECHNOLOGY DETECTION
# --------------------------------------------------

# Case-sensitive on purpose, so the verbs "react" and "express" are not
# mistaken for the React and Express.js technologies.
TECHNOLOGY_PATTERNS = {
    "Python": r"\bPython\b",
    "Java": r"\bJava\b",
    "JavaScript": r"\bJavaScript\b",
    "TypeScript": r"\bTypeScript\b",
    "PHP": r"\bPHP\b",
    "Laravel": r"\bLaravel\b",
    "Flask": r"\bFlask\b",
    "Django": r"\bDjango\b",
    "FastAPI": r"\bFastAPI\b",
    "Spring Boot": r"\bSpring Boot\b",
    "Node.js": r"\bNode(?:\.js|JS)\b",
    "Express.js": r"\bExpress(?:\.js|JS)\b",
    "React": r"\bReact(?:\.js|JS)?\b(?!\s+(?:to|on|when)\b)",
    "Angular": r"\bAngular\b",
    "Vue.js": r"\bVue(?:\.js|JS)?\b",
    "Next.js": r"\bNext\.js\b",
    "Svelte": r"\bSvelte\b",
    "Bootstrap": r"\bBootstrap\b",
    "Tailwind CSS": r"\bTailwind(?: CSS)?\b",
    "Streamlit": r"\bStreamlit\b",
    "MongoDB": r"\bMongo(?:DB)?\b",
    "PostgreSQL": r"\bPostgre(?:SQL|s)\b",
    "MySQL": r"\bMySQL\b",
    "SQLite": r"\bSQLite\b",
    "Firebase": r"\bFirebase\b",
    "Supabase": r"\bSupabase\b",
    "Redis": r"\bRedis\b",
    "RabbitMQ": r"\bRabbitMQ\b",
    "Kafka": r"\bKafka\b",
    "SQLAlchemy": r"\bSQLAlchemy\b",
    "Mongoose": r"\bMongoose\b",
    "Prisma": r"\bPrisma\b",
    "JWT": r"\bJWT\b|\bJSON Web Tokens?\b",
    "OAuth": r"\bOAuth\b",
    "Passport.js": r"\bPassport(?:\.js|JS)?\b",
    "Socket.IO": r"\bSocket\.IO\b",
    "Docker": r"\bDocker\b",
    "Kubernetes": r"\bKubernetes\b",
    "GraphQL": r"\bGraphQL\b",
    "AWS": r"\bAWS\b",
    "Heroku": r"\bHeroku\b",
    "Vercel": r"\bVercel\b",
    "Netlify": r"\bNetlify\b",
    "Nginx": r"\b[Nn]ginx\b",
}

# If the Architect chose X, mentioning Y is not a contradiction.
IMPLIED_TECHNOLOGIES = {
    "Flask": {"Python"},
    "Django": {"Python"},
    "FastAPI": {"Python"},
    "SQLAlchemy": {"Python"},
    "Streamlit": {"Python"},
    "Node.js": {"JavaScript"},
    "Express.js": {"Node.js", "JavaScript"},
    "React": {"JavaScript"},
    "Vue.js": {"JavaScript"},
    "Angular": {"JavaScript", "TypeScript"},
    "Next.js": {"React", "JavaScript", "Node.js"},
    "Mongoose": {"MongoDB", "Node.js", "JavaScript"},
    "Passport.js": {"Node.js", "JavaScript"},
    "Spring Boot": {"Java"},
    "Laravel": {"PHP"},
    "Socket.IO": {"JavaScript"},
}

_COMPILED_TECHNOLOGIES = {
    name: re.compile(pattern)
    for name, pattern in TECHNOLOGY_PATTERNS.items()
}


def find_technologies(text: str) -> set:
    return {
        name
        for name, pattern in _COMPILED_TECHNOLOGIES.items()
        if pattern.search(text or "")
    }


def allowed_technologies(architecture: str) -> set:
    """Technologies the Architect chose, plus the ones they imply."""

    chosen = find_technologies(architecture)
    allowed = set(chosen)

    for technology in chosen:
        allowed |= IMPLIED_TECHNOLOGIES.get(technology, set())

    return allowed
