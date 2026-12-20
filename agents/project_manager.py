"""
Project Manager agent.

Why this is not one big prompt any more
---------------------------------------
Llama 3.2 1B cannot reliably produce an 8-section, N-week plan with strict
formatting and full team coverage in a single call, and the Architect's output
plus the instructions already fill a small context window. So the work is split:

  * Python decides the STRUCTURE: phases, week numbers, how many weeks, how many
    tasks per week, what each task is about (taken from the Architect's actual
    modules / tables / endpoints / features), and WHICH member does each task.
    Team size and duration are inputs, nothing is hardcoded.
  * The model does what it is good at, in many small calls: it turns each
    focus item into one specific task sentence and writes a measurable weekly
    outcome, and it lists project risks with solutions.
  * Every model answer is checked. If an answer is unusable, a clearly derived
    fallback is used and the event is recorded in `repairs`, so nothing is
    changed silently.
"""

import math
import re

from agents import llm
from services.parsing import (
    ARCHITECT_SECTIONS,
    allowed_technologies,
    clean_feature,
    extract_items,
    extract_stack_line,
    find_technologies,
    has_auth,
    normalize_task,
    split_sections,
)

# --------------------------------------------------
# PROMPTS (deliberately short)
# --------------------------------------------------

WEEK_SYSTEM_PROMPT = """You are a software project manager writing one week of a project plan.
Turn each focus item into ONE specific task sentence of at most 20 words.
Use only the technology stack given. Do not mention team members or weeks.
Reply in exactly this format and nothing else:
Task 1: <task sentence>
Task 2: <task sentence>
Outcome: <one sentence describing what can be demonstrated or tested at the end of the week>"""

RISK_SYSTEM_PROMPT = """You are a software project manager listing risks for a student project.
Write exactly 4 realistic risks for this project, each with a practical solution.
Use only the technology stack given. Reply in exactly this format and nothing else:
Risk 1: <risk> | Solution: <solution>
Risk 2: <risk> | Solution: <solution>
Risk 3: <risk> | Solution: <solution>
Risk 4: <risk> | Solution: <solution>"""

MAX_CHUNK = 5  # tasks asked from the model in one call
MAX_WEEKLY_TASKS = 10  # upper bound for the team-size based task count

PHASE_NAMES = {
    "setup": "Planning & Setup",
    "backend": "Database & Backend",
    "frontend": "Frontend Development",
    "integration": "Integration",
    "release": "Testing & Deployment",
}

# Which member role handles which kind of work.
ROLE_CYCLE = ["Backend & Database", "Frontend", "Integration & QA"]
CATEGORY_ROLES = {
    "setup": None,                         # anyone
    "database": ["Backend & Database"],
    "backend": ["Backend & Database"],
    "frontend": ["Frontend"],
    "integration": ["Integration & QA", "Backend & Database"],
    "testing": ["Integration & QA"],
    "deployment": ["Integration & QA"],
    "docs": ["Integration & QA", "Frontend"],
}


# --------------------------------------------------
# 1. WHAT THE ARCHITECT ACTUALLY DESIGNED
# --------------------------------------------------

def build_digest(architecture: str) -> dict:
    sections = split_sections(architecture, ARCHITECT_SECTIONS)

    features = [
        clean_feature(item)
        for item in extract_items(
            sections.get("functional requirements", ""), "list", 8
        )
    ]
    features = [f for f in features if len(f) >= 3]

    return {
        "stack": extract_stack_line(architecture),
        "features": features,
        "modules": extract_items(
            sections.get("main software modules", ""), "list", 8
        ),
        "entities": extract_items(
            sections.get("database design", ""), "entities", 8
        ),
        "endpoints": extract_items(
            sections.get("api design", ""), "endpoints", 12
        ),
        "auth": has_auth(architecture),
    }


# --------------------------------------------------
# 2. PHASES
# --------------------------------------------------

_EXTRA_WEIGHTS = {
    "setup": 0.10,
    "backend": 0.30,
    "frontend": 0.30,
    "integration": 0.15,
    "release": 0.15,
}


def plan_phases(total_weeks: int) -> list:
    """
    Split any number of weeks into phases.
    Returns [{"name", "kinds", "weeks": [week numbers]}].
    """

    n = total_weeks

    if n == 1:
        groups = [("Build, Test & Release",
                   ["setup", "backend", "frontend", "integration", "release"], 1)]
    elif n == 2:
        groups = [
            ("Setup & Backend", ["setup", "backend"], 1),
            ("Frontend, Integration & Release",
             ["frontend", "integration", "release"], 1),
        ]
    elif n == 3:
        groups = [
            ("Setup & Backend", ["setup", "backend"], 1),
            ("Frontend & Integration", ["frontend", "integration"], 1),
            ("Testing & Deployment", ["release"], 1),
        ]
    elif n == 4:
        groups = [
            (PHASE_NAMES["setup"], ["setup"], 1),
            (PHASE_NAMES["backend"], ["backend"], 1),
            ("Frontend & Integration", ["frontend", "integration"], 1),
            (PHASE_NAMES["release"], ["release"], 1),
        ]
    else:
        kinds = ["setup", "backend", "frontend", "integration", "release"]
        extras = n - len(kinds)
        counts = {k: 1 + int(extras * _EXTRA_WEIGHTS[k]) for k in kinds}
        leftover = n - sum(counts.values())
        order = sorted(
            kinds,
            key=lambda k: extras * _EXTRA_WEIGHTS[k]
            - int(extras * _EXTRA_WEIGHTS[k]),
            reverse=True,
        )
        for i in range(leftover):
            counts[order[i % len(order)]] += 1
        groups = [(PHASE_NAMES[k], [k], counts[k]) for k in kinds]

    phases = []
    week = 1

    for name, kinds, count in groups:
        phases.append({
            "name": name,
            "kinds": kinds,
            "weeks": list(range(week, week + count)),
        })
        week += count

    return phases


# --------------------------------------------------
# 3. WORK ITEMS PER PHASE (from the Architect's design)
# --------------------------------------------------

def _item(label, category, subject):
    return {"label": label, "category": category, "subject": subject}


def build_pool(kind: str, digest: dict) -> list:
    features = digest["features"]
    modules = digest["modules"]
    entities = digest["entities"]
    endpoints = digest["endpoints"]
    stack = digest["stack"]
    pool = []

    if kind == "setup":
        pool.append(_item(
            "Set up the project repository and development environment"
            + (f" ({stack})" if stack else ""),
            "setup", "the development environment"))
        if features:
            pool.append(_item(
                "Confirm scope and priorities for: "
                + "; ".join(features[:3]),
                "setup", "the project scope"))
        else:
            pool.append(_item(
                "Confirm project scope and prioritise the core features",
                "setup", "the project scope"))
        if entities:
            pool.append(_item(
                "Design the database schema for: " + ", ".join(entities[:4]),
                "database", "the database schema"))
        else:
            pool.append(_item(
                "Design the database schema from the Architect's design",
                "database", "the database schema"))
        pool.append(_item(
            "Sketch the user interface screens for the main features",
            "frontend", "the interface screens"))

    elif kind == "backend":
        for entity in entities:
            pool.append(_item(
                f"Create the {entity} data model and its relationships",
                "database", f"the {entity} data model"))
        if digest["auth"]:
            pool.append(_item(
                "Implement user authentication and access control",
                "backend", "user authentication and access control"))
        for module in modules:
            name = module if re.search(r"module|service|manager|component",
                                       module, re.I) else f"{module} module"
            pool.append(_item(
                f"Implement the {name}",
                "backend", f"the {name}"))
        for i in range(0, len(endpoints), 3):
            group = endpoints[i:i + 3]
            pool.append(_item(
                "Implement API endpoints: " + ", ".join(group),
                "backend", "the API endpoints " + ", ".join(group)))
        if not (entities or modules or endpoints):
            pool.append(_item(
                "Implement the core backend logic for the main features",
                "backend", "the core backend logic"))

    elif kind == "frontend":
        pool.append(_item(
            "Build the application layout and navigation",
            "frontend", "the application layout"))
        for feature in features:
            pool.append(_item(
                f"Build the user interface for: {feature}",
                "frontend", f"the interface for {feature}"))
        pool.append(_item(
            "Add client-side input validation and clear error messages",
            "frontend", "input validation"))

    elif kind == "integration":
        for feature in features:
            pool.append(_item(
                f"Connect the interface to the backend for: {feature}",
                "integration", f"the integration of {feature}"))
        pool.append(_item(
            "Run end-to-end checks of the main user journeys",
            "integration", "the main user journeys"))

    elif kind == "release":
        for feature in features:
            pool.append(_item(
                f"Test and fix defects for: {feature}",
                "testing", f"the tests for {feature}"))
        pool.append(_item(
            "Review security: input validation and access control",
            "testing", "the security review"))
        pool.append(_item(
            "Prepare the deployment and deploy the application",
            "deployment", "the deployment"))
        pool.append(_item(
            "Write user documentation and prepare the final demo",
            "docs", "the documentation and demo"))

    return pool


_EXTENSION_VERBS = [
    "Add validation and error handling to",
    "Write automated or manual tests for",
    "Refine and polish",
    "Document",
]


def distribute(items: list, slots: int) -> list:
    """Return exactly `slots` work items for a phase."""

    if slots <= 0:
        return []

    if not items:
        items = [_item("Continue implementing the planned features",
                       "backend", "the planned features")]

    if len(items) >= slots:
        base, extra = divmod(len(items), slots)
        result = []
        position = 0

        for slot in range(slots):
            size = base + (1 if slot < extra else 0)
            group = items[position:position + size]
            position += size

            if len(group) == 1:
                result.append(dict(group[0]))
            else:
                label = "; ".join(g["label"] for g in group[:2])
                if len(group) > 2:
                    label += f" (and {len(group) - 2} related item(s))"
                result.append(_item(label, group[0]["category"],
                                    group[0]["subject"]))
        return result

    result = [dict(item) for item in items]
    round_number = 0

    while len(result) < slots:
        for item in items:
            if len(result) >= slots:
                break
            verb = _EXTENSION_VERBS[round_number % len(_EXTENSION_VERBS)]
            cycle = round_number // len(_EXTENSION_VERBS)
            label = f"{verb} {item['subject']}"
            if cycle:
                label += f" (iteration {cycle + 1})"
            result.append(_item(label, item["category"], item["subject"]))
        round_number += 1

    return result


# --------------------------------------------------
# 4. TEAM: ROLES AND ASSIGNMENT
# --------------------------------------------------

def team_roles(team_size: int) -> dict:
    return {
        member: ROLE_CYCLE[(member - 1) % len(ROLE_CYCLE)]
        for member in range(1, team_size + 1)
    }


def assign_members(weeks: list, team_size: int) -> None:
    """
    Fill slot["member"] for every task slot in `weeks` (modifies in place).

    Rule: prefer members whose role fits the task, spread work evenly, avoid
    giving one member the whole week, and guarantee that every member
    receives at least one task.
    """

    roles = team_roles(team_size)
    load = {m: 0 for m in roles}

    for week in weeks:
        in_week = {m: 0 for m in roles}

        for slot in week["slots"]:
            wanted = CATEGORY_ROLES.get(slot["category"])
            candidates = [
                m for m, role in roles.items()
                if wanted is None or role in wanted
            ] or list(roles)

            member = min(
                candidates,
                key=lambda m: (in_week[m], load[m], m),
            )

            # Do not give one member most of a week while others are free.
            if in_week[member] >= 2:
                free = [m for m in roles if in_week[m] == 0]
                if free:
                    member = min(free, key=lambda m: (load[m], m))
            slot["member"] = member
            in_week[member] += 1
            load[member] += 1

    # Coverage guarantee: move one task from the busiest member to each idle one.
    while True:
        idle = [m for m, count in load.items() if count == 0]

        if not idle:
            break

        busiest = max(load, key=lambda m: (load[m], -m))

        if load[busiest] < 2:
            break

        moved = False

        for week in reversed(weeks):
            for slot in reversed(week["slots"]):
                if slot["member"] == busiest:
                    slot["member"] = idle[0]
                    load[busiest] -= 1
                    load[idle[0]] += 1
                    moved = True
                    break
            if moved:
                break

        if not moved:
            break


# --------------------------------------------------
# 5. BUILD THE SKELETON
# --------------------------------------------------

def _split_slots(pools: dict, kinds: list, total: int) -> list:
    """Share `total` slots between the kinds of a merged phase, then distribute."""

    if len(kinds) == 1:
        return distribute(pools[kinds[0]], total)

    sizes = {k: max(len(pools[k]), 1) for k in kinds}
    whole = sum(sizes.values())
    counts = {k: 1 for k in kinds}
    spare = total - len(kinds)
    ideal = {k: spare * sizes[k] / whole for k in kinds}

    for k in kinds:
        counts[k] += int(ideal[k])

    leftover = total - sum(counts.values())

    for k in sorted(kinds, key=lambda k: ideal[k] - int(ideal[k]),
                    reverse=True)[:leftover]:
        counts[k] += 1

    items = []

    for k in kinds:
        items.extend(distribute(pools[k], counts[k]))

    return items


def build_skeleton(digest: dict, team_size: int, duration_weeks: int) -> list:
    phases = plan_phases(duration_weeks)
    weeks = []

    for phase in phases:
        pools = {kind: build_pool(kind, digest) for kind in phase["kinds"]}
        phase_weeks = len(phase["weeks"])

        # Enough slots for every member to get work, and for every kind of
        # work in a merged (short-project) phase to appear at least once.
        # Up to 5 tasks a week, so the Architect's items are not merged.
        pool_size = sum(len(p) for p in pools.values())
        # Larger teams get more parallel tasks per week, so members are not
        # idle for weeks (about three tasks for every four members, max 10).
        per_week = max(
            3,
            min(MAX_WEEKLY_TASKS, math.ceil(team_size * 0.75)),
            math.ceil(team_size / duration_weeks),
            math.ceil(len(phase["kinds"]) / phase_weeks),
            min(MAX_CHUNK, math.ceil(pool_size / phase_weeks)),
        )

        items = _split_slots(pools, phase["kinds"], phase_weeks * per_week)

        for index, week_number in enumerate(phase["weeks"]):
            weeks.append({
                "week": week_number,
                "phase": phase["name"],
                "slots": [
                    dict(item) for item in
                    items[index * per_week:(index + 1) * per_week]
                ],
            })

    assign_members(weeks, team_size)
    return weeks


# --------------------------------------------------
# 6. MODEL CALLS AND ANSWER CHECKING
# --------------------------------------------------

class ModelUnavailable(Exception):
    pass


def _strip_markup(text: str) -> str:
    return re.sub(r"[*`#]", "", text).strip()


def _tech_problem(text: str, allowed: set):
    extra = find_technologies(text) - allowed
    return ", ".join(sorted(extra)) if extra else None


def _clean_task(text: str) -> str:
    text = _strip_markup(text)
    text = re.sub(r"^(?:task\s*\d+\s*[:.)-]|[-+•]|\d+[.)])\s*", "",
                  text, flags=re.I)
    text = re.sub(r"\s*\(?\bMembers?\s+\d+.*$", "", text, flags=re.I)
    return text.strip(" -:")


def _task_ok(text: str, seen: set, allowed: set):
    """Return None if fine, otherwise the reason it is unusable."""

    words = text.split()

    if len(words) < 3:
        return "too short"
    if len(words) > 40:
        return "too long"
    if re.search(r"\.\.\.|<|>", text):
        return "placeholder text"
    if re.search(r"\b(Member|Week)\s+\d+", text, re.I):
        return "mentions members or weeks"
    if re.match(r"(?i)focus", text):
        return "echoed the prompt"
    if normalize_task(text) in seen:
        return "repeats an earlier task"

    tech = _tech_problem(text, allowed)
    if tech:
        return f"introduced technology not in the architecture ({tech})"

    return None


def _ask_week(week, chunk, project, digest, history, total_weeks, temperature):
    focus_lines = "\n".join(
        f"Task {i + 1}: {slot['label']}" for i, slot in enumerate(chunk)
    )
    previous = "; ".join(history[-6:]) or "nothing yet"

    user = (
        f"Project: {project}\n"
        f"Technology stack: {digest['stack'] or 'as chosen by the architect'}\n"
        f"Week {week['week']} of {total_weeks} - phase: {week['phase']}\n"
        f"Already planned earlier (do not repeat): {previous}\n"
        f"Focus items:\n{focus_lines}\n"
        f"Write {len(chunk)} task line(s) and the Outcome line now."
    )

    return llm.chat(
        WEEK_SYSTEM_PROMPT,
        user,
        num_predict=70 * len(chunk) + 70,
        temperature=temperature,
    )


def _parse_week_reply(reply: str, count: int):
    tasks = {}
    outcome = ""

    for line in reply.splitlines():
        clean = _strip_markup(line)

        match = re.match(r"(?i)^\s*(?:task\s*)?(\d+)\s*[:.)-]\s*(.+)$", clean)
        if match:
            tasks.setdefault(int(match.group(1)), match.group(2))
            continue

        match = re.match(r"(?i)^\s*outcomes?\s*:\s*(.+)$", clean)
        if match and not outcome:
            outcome = match.group(1).strip()

    return [tasks.get(i + 1, "") for i in range(count)], outcome


def fill_week(week, project, digest, history, total_weeks, allowed,
              repairs, state):
    """Fill week['tasks'] (list of (text, member)) and week['outcome']."""

    slots = week["slots"]
    outcome = ""
    final_tasks = [None] * len(slots)
    sources = ["model"] * len(slots)
    seen = {normalize_task(t) for t in history}

    for start in range(0, len(slots), MAX_CHUNK):
        chunk = slots[start:start + MAX_CHUNK]
        chosen = [None] * len(chunk)
        reasons = ["no answer"] * len(chunk)
        chunk_outcome = ""

        for attempt, temperature in enumerate((0.1, 0.4)):
            try:
                reply = _ask_week(
                    week, chunk, project, digest, history,
                    total_weeks, temperature,
                )
            except Exception as error:
                if not state["any_success"]:
                    raise ModelUnavailable(str(error))
                reasons = [f"model error: {error}"] * len(chunk)
                continue

            state["any_success"] = True
            parsed, parsed_outcome = _parse_week_reply(reply, len(chunk))
            chunk_outcome = chunk_outcome or parsed_outcome

            for i, raw in enumerate(parsed):
                if chosen[i] is not None:
                    continue
                text = _clean_task(raw)
                problem = _task_ok(text, seen, allowed)
                if problem is None:
                    chosen[i] = text
                    seen.add(normalize_task(text))
                else:
                    reasons[i] = problem

            if all(c is not None for c in chosen):
                break

        for i, slot in enumerate(chunk):
            if chosen[i] is None:
                chosen[i] = slot["label"]
                sources[start + i] = "fallback"
                seen.add(normalize_task(slot["label"]))
                repairs.append(
                    f"Week {week['week']}, task {start + i + 1}: model "
                    f"answer rejected ({reasons[i]}); used the planned "
                    f"item from the Architect's design instead."
                )
            final_tasks[start + i] = chosen[i]

        if start == 0:
            outcome = chunk_outcome

    problem = None

    if not outcome:
        problem = "no answer"
    elif len(outcome.split()) < 4:
        problem = "too short"
    elif len(outcome.split()) > 45:
        problem = "too long"
    elif re.search(r"\b(Member|Week)\s+\d+|\.\.\.|<|>", outcome, re.I):
        problem = "invalid content"
    else:
        tech = _tech_problem(outcome, allowed)
        if tech:
            problem = f"introduced technology not in the architecture ({tech})"

    if problem:
        outcome = (
            "Work completed, demonstrated and reviewed: "
            + final_tasks[0].rstrip(".")
        )
        repairs.append(
            f"Week {week['week']}: outcome rejected ({problem}); "
            f"derived it from the first task."
        )

    week["tasks"] = [
        (text, slot["member"]) for text, slot in zip(final_tasks, slots)
    ]
    week["sources"] = sources
    week["outcome"] = outcome.rstrip(".") + "."
    week["outcome_source"] = "fallback" if problem else "model"

    history.extend(text for text, _ in week["tasks"])


def generate_risks(idea, digest, team_size, duration_weeks, skill_level,
                   allowed, repairs, state):
    user = (
        f"Project: {idea[:300]}\n"
        f"Technology stack: {digest['stack'] or 'as chosen by the architect'}\n"
        f"Team: {team_size} members, skill level {skill_level}, "
        f"{duration_weeks} weeks.\n"
        f"Main features: {'; '.join(digest['features'][:5]) or 'see project'}\n"
        f"Write the 4 risks now."
    )

    risks = []

    for temperature in (0.1, 0.4):
        try:
            reply = llm.chat(RISK_SYSTEM_PROMPT, user, 380, temperature)
        except Exception as error:
            if not state["any_success"]:
                raise ModelUnavailable(str(error))
            break

        state["any_success"] = True
        risks = []

        for line in reply.splitlines():
            match = re.match(
                r"(?i)^\s*(?:risk\s*\d*\s*[:.)-]|\d+[.)]|[-*])\s*(.+?)\s*\|\s*"
                r"solution\s*:\s*(.+)$",
                _strip_markup(line),
            )
            if not match:
                continue
            risk, solution = match.group(1).strip(), match.group(2).strip()
            if (
                len(risk.split()) >= 3
                and len(solution.split()) >= 3
                and "..." not in risk + solution
                and not _tech_problem(risk + " " + solution, allowed)
            ):
                risks.append((risk, solution))

        if len(risks) >= 3:
            return risks[:5]

    repairs.append(
        "Risks section: model answer unusable; used generic risks "
        "adapted to the team size, duration and skill level."
    )

    return [
        ("The scope is larger than the available time.",
         f"Build the core features first and treat the rest as optional "
         f"within the {duration_weeks}-week limit."),
        ("Components built by different members do not fit together.",
         "Agree on the API contract and data model in the first weeks and "
         "integrate early and often."),
        ("Work is unevenly shared or one member becomes a bottleneck.",
         f"Review the weekly assignments of the {team_size} members and "
         f"rebalance when someone is blocked."),
        (f"Learning curve for a {skill_level.lower()} team.",
         "Keep the chosen technologies, follow their official tutorials "
         "and pair members on the hardest tasks."),
    ]


# --------------------------------------------------
# 7. ASSEMBLE THE PLAN
# --------------------------------------------------

def _member_list(members) -> str:
    return ", ".join(f"Member {m}" for m in sorted(members))


def build_dependencies(digest: dict, phases: list) -> list:
    """Dependency statements (markdown bullets) between phases and work."""

    dep = []
    for earlier, later in zip(phases, phases[1:]):
        dep.append(
            f"- **{later['name']}** starts after the main results of "
            f"**{earlier['name']}** are in place."
        )
    if digest["entities"]:
        dep.append(
            "- Data models (" + ", ".join(digest["entities"][:4])
            + ") must exist before the API endpoints that use them."
        )
    if digest["auth"]:
        dep.append("- Authentication must work before protected features "
                   "are connected to the interface.")
    dep.append("- Each interface screen needs its backend endpoint before "
               "integration work on it begins.")
    dep.append("- Testing and deployment need the integrated application.")
    return dep


def build_deliverables(digest: dict) -> list:
    """Expected deliverables (markdown bullets) taken from the design."""

    deliverables = []
    if digest["entities"]:
        deliverables.append(
            "- Database with: " + ", ".join(digest["entities"][:6]))
    if digest["modules"]:
        deliverables.append(
            "- Working backend modules: " + ", ".join(digest["modules"][:6]))
    if digest["endpoints"]:
        deliverables.append(
            f"- {len(digest['endpoints'])} API endpoint(s) as designed")
    if digest["features"]:
        deliverables.append(
            "- Features usable end to end: "
            + "; ".join(digest["features"][:6]))
    deliverables.append("- Tested and deployed application")
    deliverables.append("- Documentation and final demo")
    return deliverables


def render_plan(idea, digest, weeks, phases, risks, team_size,
                duration_weeks, skill_level) -> str:

    roles = team_roles(team_size)
    out = []

    # 1. Summary
    out.append("# 1. Project Summary")
    out.append(
        f"**Project:** {idea}\n\n"
        f"**Team:** {team_size} member(s), {skill_level} level  \n"
        f"**Duration:** {duration_weeks} week(s)  \n"
        + (f"**Technology stack (from the Architect):** {digest['stack']}  \n"
           if digest["stack"] else "")
        + "**Goal:** Deliver the functionality defined in the Architect's "
          "design within the deadline."
    )

    # 2. Phases
    out.append("\n# 2. Development Phases")
    lines = []
    for number, phase in enumerate(phases, 1):
        first, last = phase["weeks"][0], phase["weeks"][-1]
        span = f"Week {first}" if first == last else f"Weeks {first}-{last}"
        lines.append(f"{number}. **{phase['name']}** ({span})")
    out.append("\n".join(lines))

    # 3. Weekly timeline
    out.append("\n# 3. Weekly Timeline")
    for week in weeks:
        members = {m for _, m in week["tasks"]}
        out.append(f"\n### Week {week['week']}: {week['phase']}")
        out.append("\n**Tasks:**\n")
        out.append("\n".join(
            f"- {text} (Member {member})" for text, member in week["tasks"]
        ))
        out.append(f"\n**Responsible Members:** {_member_list(members)}")
        out.append(f"\n**Expected Outcome:** {week['outcome']}")

    # 4. Task distribution
    out.append("\n# 4. Task Distribution")
    for member in range(1, team_size + 1):
        own = [
            (week["week"], text)
            for week in weeks
            for text, m in week["tasks"] if m == member
        ]
        out.append(f"\n**Member {member} - {roles[member]}** "
                   f"({len(own)} task{'s' if len(own) != 1 else ''})")
        shown = own[:6]
        out.append("\n".join(f"- Week {w}: {t}" for w, t in shown))
        if len(own) > len(shown):
            out.append(f"- ...and {len(own) - len(shown)} more in the "
                       f"weekly timeline")

    # 5. Dependencies
    out.append("\n# 5. Task Dependencies")
    out.append("\n".join(build_dependencies(digest, phases)))

    # 6. Deliverables
    out.append("\n# 6. Expected Deliverables")
    out.append("\n".join(build_deliverables(digest)))

    # 7. Risks
    out.append("\n# 7. Project Risks and Solutions")
    out.append("\n".join(
        f"- **Risk:** {risk}  \n  **Solution:** {solution}"
        for risk, solution in risks
    ))

    # 8. Testing and deployment
    test_weeks = [
        w["week"] for w in weeks
        if any(re.search(r"\b(test|tests|testing)\b", t, re.I)
               for t, _ in w["tasks"])
    ]
    out.append("\n# 8. Testing and Deployment Plan")
    plan = [
        "- **Functional testing:** check every feature against the "
        "requirements in the Architect's design.",
        "- **Integration testing:** verify the interface, API and database "
        "work together.",
        "- **Debugging:** fix defects found during testing before the "
        "deadline.",
        f"- **Deployment:** release in Week {duration_weeks} "
        f"({digest['stack'] or 'using the Architect-selected stack'}).",
    ]
    if test_weeks:
        plan.append(
            "- **Testing activity appears in:** "
            + ", ".join(f"Week {w}" for w in test_weeks[:12])
        )
    out.append("\n".join(plan))

    return "\n".join(out).strip() + "\n"


# --------------------------------------------------
# PUBLIC ENTRY POINT
# --------------------------------------------------

def build_project_plan(
    idea: str,
    architecture: str,
    team_size: int,
    duration_weeks: int,
    skill_level: str,
    progress=None,
    repairs=None,
) -> dict:
    """
    Run the Project Manager and return BOTH the markdown and the structure.

    Returns {"markdown", "digest", "phases", "weeks", "risks", "roles",
    "repairs"}. ``weeks`` is a list of {"week", "phase", "tasks": [(text,
    member)], "sources": ["model" | "fallback"], "outcome", "outcome_source"}.

    Raises ModelUnavailable if the model cannot be reached at all.
    progress(done, total, message) is called after each model call.
    """

    if repairs is None:
        repairs = []

    digest = build_digest(architecture)
    phases = plan_phases(duration_weeks)
    weeks = build_skeleton(digest, team_size, duration_weeks)
    allowed = allowed_technologies(architecture)

    total = len(weeks) + 1
    state = {"any_success": False}
    history = []
    project = re.sub(r"\s+", " ", idea).strip()[:300]

    for done, week in enumerate(weeks):
        if progress:
            progress(done, total,
                     f"Planning week {week['week']} of {duration_weeks}")
        fill_week(week, project, digest, history, duration_weeks,
                  allowed, repairs, state)

    if progress:
        progress(len(weeks), total, "Assessing project risks")

    risks = generate_risks(project, digest, team_size, duration_weeks,
                           skill_level, allowed, repairs, state)

    if progress:
        progress(total, total, "Roadmap complete")

    markdown = render_plan(idea.strip(), digest, weeks, phases, risks,
                           team_size, duration_weeks, skill_level)

    return {
        "markdown": markdown,
        "digest": digest,
        "phases": phases,
        "weeks": weeks,
        "risks": risks,
        "roles": team_roles(team_size),
        "repairs": repairs,
    }


def generate_project_plan(
    idea: str,
    architecture: str,
    team_size: int,
    duration_weeks: int,
    skill_level: str,
    progress=None,
    repairs=None,
) -> str:
    """
    Return the project roadmap as markdown.

    progress(done, total, message) is called after each model call.
    repairs, if a list, receives one line for every model answer that had to
    be replaced by a derived fallback.
    """

    try:
        result = build_project_plan(
            idea, architecture, team_size, duration_weeks, skill_level,
            progress=progress, repairs=repairs,
        )
    except ModelUnavailable as error:
        return f"Project Manager Agent Error: {error}"

    return result["markdown"]
