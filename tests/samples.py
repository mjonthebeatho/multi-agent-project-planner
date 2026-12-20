"""Architect outputs used by the offline tests."""

ARCH_TABLE = """# 1. Project Overview
A student task manager.

# 2. Functional Requirements
- The system shall allow users to register and log in.
- The system shall allow users to create, edit and delete tasks.
- Users can organise tasks into projects.
- Users can set deadlines and receive reminders.

# 3. Non-Functional Requirements
- Responsive, secure, reliable.

# 4. Recommended Technology Stack
| Component | Selected Technology | Reason |
|---|---|---|
| Frontend | React | Popular |
| Backend | Flask | Simple |
| Database | SQLite | Lightweight |
| Authentication | JWT | Stateless |

# 5. System Architecture
React talks to Flask over REST. Flask uses SQLite.

# 6. Main Software Modules
- **User Module**: registration and login
- **Task Module**: task CRUD
- **Project Module**: grouping

# 7. Database Design
- Users table: id INT PK, email TEXT, password_hash TEXT
- Tasks table: id INT PK, user_id INT FK, title TEXT
- Projects table: id INT PK, name TEXT

# 8. API Design
| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| POST | /api/register | Register | No |
| POST | /api/login | Login | No |
| GET | /api/tasks | List tasks | Yes |
| POST | /api/tasks | Create task | Yes |
| DELETE | /api/tasks/{id} | Delete | Yes |

# 9. Security Design
Passwords hashed. JWT tokens.

# 10. Technical Challenges and Solutions
- Token expiry handled with refresh.

# 11. Development Recommendations
Build backend first.
"""

ARCH_ALT = """**1. Project Overview**
Blog site.
**2. Functional Requirements**
1. Visitors can read posts
2. Authors can write posts
**3. Non-Functional Requirements**
Fast.
## 4. Recommended Technology Stack
- Frontend: Vue.js
- Backend: Express.js on Node.js
- Database: MongoDB
**5. System Architecture**
Monolith.
**6. Main Software Modules**
1. Post Manager
2. Comment Manager
**7. Database Design**
Posts collection and Comments collection.
**8. API Design**
GET /posts, POST /posts, GET /posts/:id
**9. Security Design**
Input validation.
**10. Technical Challenges and Solutions**
None.
**11. Development Recommendations**
Start simple.
"""


# Style a mid-sized model often produces: bold entity headings with the
# fields as nested bullets, and a prose architecture section.
ARCH_NESTED = """# 1. Project Overview
Orbit is a knowledge hub for remote teams. It lets members write and search articles.

# 2. Functional Requirements
- Members can create workspaces and invite teammates.
- Members can write and edit articles with version history.
- Members can search articles by keyword.

# 3. Non-Functional Requirements
- Search results appear within two seconds.
- All data is protected by role-based access.

# 4. Recommended Technology Stack
| Component | Selected Technology | Reason |
|---|---|---|
| Frontend | React (JavaScript library) | Familiar |
| Backend | FastAPI | Fast to build |
| Database | PostgreSQL | Relational |

# 5. System Architecture
A modular monolith: the React client calls the FastAPI service which stores data in PostgreSQL.

# 6. Main Software Modules
- **Identity Module** - handles sign-up, login and roles
- **Article Module** - stores articles and their versions
- **Search Module** - indexes and queries articles

# 7. Database Design
**Users table**
- id (PK)
- email
- name

**Articles table**
- id (PK)
- author_id (FK to Users)
- title
- body

# 8. API Design
- POST /api/login - log in
- GET /api/articles - list articles
- POST /api/articles - create article

# 9. Security Design
Passwords are hashed with bcrypt. JWT tokens protect the API.

# 10. Technical Challenges and Solutions
- Search speed: use a database index.

# 11. Development Recommendations
Build the identity module first.
"""

