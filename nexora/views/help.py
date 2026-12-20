"""Help & documentation. Describes what the app actually does today (see README)."""
import streamlit as st

from ..components import go, html, page_header, topbar

SECTIONS = [
    ("How to create a project", """
1. Open **Create project** in the sidebar.
2. Fill in the **project title**, a **description** (what it should do, who it is for, what version 1 must include),
   the **project type**, **team size**, **duration in weeks** and the **team's experience level**.
3. Press **Generate Project Plan**. The **AI workspace** shows both agents working, with a live log and a progress bar.
4. When it finishes, the plan is saved to your account automatically and appears under **My projects**.

If generation fails (for example Ollama is not running or the model is not installed) you see the error and
**nothing is saved** - NEXORA AI never replaces a failed run with sample data.
"""),
    ("How the AI Software Architect and AI Project Manager work together", """
* The **Software Architect** agent reads your brief and writes the technical design: requirements, technology
  stack, system architecture, database schema and modules.
* The **Project Manager** agent then works from the Architect's *actual output*: it builds the phases, the weekly tasks,
  who does what, weekly outcomes and risks.
* A **validation** step checks the result (week count, idle team members, testing near the end, technologies the
  Architect did not choose, ...) and lists any warnings.
* The application decides the structure (phases, week numbers, assignments); the model writes the wording. When
  the model's wording is unusable, a template text is used and **clearly marked**: tasks are tagged `template`
  and the plan lists the *fallbacks used*.
"""),
    ("How to read the generated project plan", """
Open **Project plan** (choose the project at the top if you have several). It shows the requirements and technology
stack, the system architecture, the database schema, the phases, the **weekly timeline** with the team member
for each task, the allocation per member, dependencies, deliverables, risks and the **validation & fallback report**.
Use **Download project blueprint** for a Markdown copy.

This is the *original* plan. It is saved read-only: later progress reports never change it.
"""),
    ("How to use the timeline", """
**Timeline** shows the delivery roadmap week by week, anchored to the project's **start date** (change it under
**My projects > Manage**).

* The bars are the original AI schedule; the filled part shows the **actual** completion calculated from your task statuses.
* **Planned vs actual** compares the percentage planned by today with the percentage actually completed and shows
  whether you are ahead, on track or behind. A task that is not completed after its planned week counts as **delayed**.
* Milestones are shown as completed, delayed, upcoming or scheduled, and your earlier weekly reports are listed as history.
"""),
    ("How to submit weekly progress", """
Open **Weekly progress**. The project owner (team lead) submits **one report per project per week**:

1. Set each task's status: *not started*, *in progress*, *completed* or *delayed*.
2. Write the **challenges**, **notes** and **goals for next week**.
3. Press **Submit weekly report**. Submitting the same week again is a **revision** - the earlier version is kept in the
   **Report history** and no duplicate is created.

The **Task board** tab saves task statuses on their own, between reports. Everything is stored permanently in your account.
"""),
    ("How to manage saved projects", """
**My projects** lists every project in your account. From there you can open a project's plan, timeline or
weekly progress, and under **Manage** rename it, change its start date or delete it. Deleting needs a confirmation
and permanently removes the project with its plan, tasks and reports.

Projects belong to your account only; other users cannot see or change them. They stay saved after you log out
and after the app restarts.
"""),
    ("Your account", """
**Profile** lets you change your name and email address. **Settings** shows your account information and lets you
change your password. **Log out** ends the session but keeps all saved data.
"""),
    ("Known limitations", """
* **Generation runs locally** on your computer through Ollama, so it needs Ollama running and the model downloaded.
  Time grows with the project length (one model call per week plus risks) and depends on your hardware and model.
* **Quality depends on the model.** The small default model (`llama3.2:1b`) is fast but often triggers template
  fallbacks; a larger model set with `NEXORA_MODEL` gives better text.
* Passwords cannot be recovered by email (no email service is configured).
* The login is not kept when you refresh the browser page - log in again; your data is still there.
* Each project has a single owner; there are no shared or multi-user projects.
* Progress percentages count every task equally.
"""),
]


def render():
    topbar("help")
    page_header("HELP", "Help & documentation", "How NEXORA AI works and how to get the most out of it.")

    with st.container(key="card_help_intro"):
        html('<div class="nx-h3">What NEXORA AI does</div>')
        st.markdown(
            "NEXORA AI turns a project idea into a structured, week-by-week plan. Two AI agents - a **Software "
            "Architect** and a **Project Manager** - run on a local model (Ollama) and produce the technical design "
            "and a delivery schedule. Plans are saved to your account, and you then track real progress against the "
            "original schedule with weekly reports."
        )
        c1, c2, _ = st.columns([1, 1, 3])
        c1.button("Create a project", key="help_create", type="primary", on_click=go, args=("create",))
        c2.button("My projects", key="help_projects", on_click=go, args=("projects",))

    for i, (title, body) in enumerate(SECTIONS):
        with st.expander(title, expanded=(i == 0)):
            st.markdown(body.strip())
