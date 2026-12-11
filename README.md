# EduCore – Student and Course Management System

## 1. Project Introduction

**EduCore** is a production-grade, secure, and modular RESTful backend application for managing academic courses, student enrollments, and role-based user access. Built with **FastAPI**, **SQLAlchemy 2.0 ORM**, **MySQL 8.0**, **Alembic**, **Pydantic v2**, **bcrypt**, and **JWT**, it enforces strict relational integrity, atomic database transactions, centralized error handling, and comprehensive automated testing.

---

## 2. Problem Statement

Educational institutions and training academies frequently struggle with fragmented student and course records that lack referential integrity, leading to orphaned student records, accidental deletion of active courses, duplicate enrollments, weak validation, and unauthorized access to student PII. EduCore solves these challenges by enforcing relational database constraints, transactional safety, strict input validation, and role-based access control (RBAC).

---

## 3. Project Objectives

- Enforce a normalized relational database schema in MySQL with explicit primary keys, foreign keys, unique constraints, check constraints, and indexes.
- Support full Student and Course lifecycle management including search, filtering, pagination, sorting, course reassignment, and enrollment statistics.
- Guarantee atomic multi-table operations (such as student registration with user account creation) using SQLAlchemy transactions with automatic rollback on failure.
- Protect all endpoints with stateless JWT authentication, bcrypt password hashing, RBAC (`admin` vs `student`), and strict student record ownership verification.
- Provide full OpenAPI/Swagger documentation, a ready-to-use Postman collection, SQL schema/stored procedure scripts, and an automated Pytest suite.

---

## 4. Technology Stack

| Layer | Technology |
| :--- | :--- |
| **Language** | Python 3.13 |
| **Web Framework** | FastAPI |
| **Database** | MySQL 8.0 (InnoDB, `utf8mb4`) |
| **ORM** | SQLAlchemy 2.0 |
| **Migrations** | Alembic |
| **Validation & Settings** | Pydantic v2 & Pydantic Settings |
| **Authentication** | PyJWT (HS256 JWT) |
| **Password Hashing** | `bcrypt` |
| **Testing** | Pytest + HTTPX (`TestClient`) |
| **API Docs** | Swagger UI (`/docs`), ReDoc (`/redoc`), Postman Collection |

---

## 5. Architecture Overview

EduCore follows a layered, separation-of-concerns architecture:

1. **API Layer (`app/api/v1/`)**: HTTP route definitions, OpenAPI metadata, query/path validation, and dependency injection (`require_admin`, `get_current_user`, `verify_student_access`).
2. **Schema Layer (`app/schemas/`)**: Pydantic v2 request/response DTOs enforcing strict business validation policies (name characters, email normalization, E.164-compatible phone policy, positive durations, password complexity).
3. **Service Layer (`app/services/`)**: Core business logic, SQL `JOIN` / aggregation queries, row-level locking (`SELECT ... FOR UPDATE`), and atomic transaction boundaries (`commit` / `rollback`).
4. **Data & Model Layer (`app/models/`, `app/db/`)**: SQLAlchemy 2.0 declarative models, constraint naming conventions, connection pooling, and session lifecycle management.
5. **Core & Security (`app/core/`)**: Environment configuration, bcrypt hashing, JWT signing/verification, custom domain exceptions, and centralized JSON error handlers.

---

## 6. Database Schema

### `courses`
| Column | Type | Constraints |
| :--- | :--- | :--- |
| `course_id` | `INT` | Primary Key, Auto Increment |
| `course_name` | `VARCHAR(150)` | NOT NULL, Indexed |
| `course_code` | `VARCHAR(50)` | UNIQUE, NOT NULL |
| `course_duration` | `INT` | NOT NULL, `CHECK (course_duration > 0)` |
| `duration_unit` | `ENUM('months', 'weeks')` | NOT NULL |
| `description` | `TEXT` | NULL |
| `created_at` | `TIMESTAMP` | NOT NULL, Default `CURRENT_TIMESTAMP` |
| `updated_at` | `TIMESTAMP` | NOT NULL, Default `CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP` |

### `students`
| Column | Type | Constraints |
| :--- | :--- | :--- |
| `student_id` | `INT` | Primary Key, Auto Increment |
| `full_name` | `VARCHAR(150)` | NOT NULL, Indexed |
| `email` | `VARCHAR(255)` | UNIQUE, NOT NULL |
| `phone` | `VARCHAR(20)` | NOT NULL |
| `date_of_birth` | `DATE` | NULL |
| `address` | `TEXT` | NULL |
| `course_id` | `INT` | NOT NULL, FK -> `courses.course_id` (`ON UPDATE CASCADE`, `ON DELETE RESTRICT`), Indexed |
| `created_at` | `TIMESTAMP` | NOT NULL, Default `CURRENT_TIMESTAMP` |
| `updated_at` | `TIMESTAMP` | NOT NULL, Default `CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP` |

### `users`
| Column | Type | Constraints |
| :--- | :--- | :--- |
| `user_id` | `INT` | Primary Key, Auto Increment |
| `username` | `VARCHAR(50)` | UNIQUE, NOT NULL |
| `email` | `VARCHAR(255)` | UNIQUE, NOT NULL |
| `password_hash` | `VARCHAR(255)` | NOT NULL |
| `role` | `ENUM('admin', 'student')` | NOT NULL |
| `student_id` | `INT` | NULL, UNIQUE, FK -> `students.student_id` (`ON UPDATE CASCADE`, `ON DELETE CASCADE`) |
| `is_active` | `BOOLEAN` | NOT NULL, Default `TRUE` |
| `created_at` | `TIMESTAMP` | NOT NULL, Default `CURRENT_TIMESTAMP` |

---

## 7. Entity Relationships

```
+---------------+         1 : N          +---------------+         1 : 0..1       +---------------+
|    courses    |-----------------------<|   students    |-----------------------o|     users     |
+---------------+  ON DELETE RESTRICT    +---------------+   ON DELETE CASCADE    +---------------+
| PK course_id  |  ON UPDATE CASCADE     | PK student_id |   ON UPDATE CASCADE    | PK user_id    |
| UQ course_code|                        | FK course_id  |                        | FK student_id |
+---------------+                        +---------------+                        +---------------+
```

- **One-to-Many (`courses` -> `students`)**: One course can have many students; each student is enrolled in exactly one course at a time. `ON DELETE RESTRICT` prevents deleting a course while students remain enrolled.
- **Optional One-to-One (`students` -> `users`)**: Each student account links to at most one user login. Deleting a student safely removes their linked login without affecting the course or sibling students.

---

## 8. Project Directory Structure

```text
educore/
├── alembic/
│   ├── versions/
│   │   └── 20261210_0001_initial_schema.py
│   ├── env.py
│   └── script.py.mako
├── app/
│   ├── api/
│   │   ├── dependencies.py
│   │   └── v1/
│   │       ├── endpoints/
│   │       │   ├── auth.py
│   │       │   ├── courses.py
│   │       │   └── students.py
│   │       └── router.py
│   ├── core/
│   │   ├── config.py
│   │   ├── exception_handlers.py
│   │   ├── exceptions.py
│   │   └── security.py
│   ├── db/
│   │   ├── base.py
│   │   └── session.py
│   ├── models/
│   │   ├── course.py
│   │   ├── student.py
│   │   └── user.py
│   ├── schemas/
│   │   ├── auth.py
│   │   ├── common.py
│   │   ├── course.py
│   │   └── student.py
│   ├── services/
│   │   ├── auth_service.py
│   │   ├── course_service.py
│   │   └── student_service.py
│   └── main.py
├── docs/
│   └── screenshots/
│       ├── frontend_admin_dashboard.png
│       └── swagger_api_verification.png
├── frontend/
│   ├── app.js
│   ├── index.html
│   └── styles.css
├── output/
│   ├── 01_login_portal_admin_student_selector.png
│   ├── 02_admin_dashboard_and_create_course.png
│   ├── 03_admin_course_enrolled_students.png
│   ├── 04_admin_students_list_with_courses.png
│   ├── 05_admin_update_and_reassign_course.png
│   ├── 06_admin_restrict_enrolled_delete_409.png
│   ├── 07_student_login_portal_and_course.png
│   ├── 08_swagger_ui_students_api_200.png
│   ├── 09_swagger_ui_student_rbac_403.png
│   ├── 10_swagger_ui_enrollment_stats_200.png
│   └── 11_live_railway_production_deployment.png
├── postman/
│   └── EduCore.postman_collection.json
├── scripts/
│   └── create_admin.py
├── sql/
│   ├── schema.sql
│   ├── seed.sql
│   └── stored_procedures.sql
├── tests/
│   ├── conftest.py
│   ├── test_auth.py
│   ├── test_authorization.py
│   ├── test_courses.py
│   ├── test_database.py
│   ├── test_edge_cases.py
│   ├── test_frontend.py
│   ├── test_stored_procedures.py
│   └── test_students.py
├── .env.example
├── .gitignore
├── alembic.ini
├── pytest.ini
├── requirements.txt
└── README.md
```

---

## 9. Installation Instructions

```bash
git clone <your-repo-url>
cd educore

# Create and activate virtual environment
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt
```

---

## 10. Environment Configuration

Copy `.env.example` to `.env` and fill in your local MySQL credentials and a strong random JWT secret:

```bash
cp .env.example .env
```

Generate a cryptographically secure `JWT_SECRET_KEY`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

---

## 11. Database Setup

Create the MySQL databases and dedicated user:

```sql
CREATE DATABASE IF NOT EXISTS educore_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE IF NOT EXISTS educore_test_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'educore_user'@'localhost' IDENTIFIED BY 'your_strong_password';
GRANT ALL PRIVILEGES ON educore_db.* TO 'educore_user'@'localhost';
GRANT ALL PRIVILEGES ON educore_test_db.* TO 'educore_user'@'localhost';
FLUSH PRIVILEGES;
```

Optional standalone SQL scripts (including stored procedures):
- Schema DDL: `sql/schema.sql`
- Stored Procedures: `sql/stored_procedures.sql`
- Sample Course Seed: `sql/seed.sql`

---

## 12. Migration Instructions

Apply database migrations with Alembic:

```bash
alembic upgrade head
```

Create an initial Administrator account securely via CLI:

```bash
python -m scripts.create_admin --username admin --email admin@educore.example.com
```

---

## 13. Application Execution

Start the development server with Uvicorn:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Interactive UI and API documentation are available at:
- **Live Cloud Deployment (Railway)**: https://educore-api-production-01a08153.up.railway.app/ (Swagger UI: https://educore-api-production-01a08153.up.railway.app/docs)
- **Local Web Dashboard (Frontend)**: `http://localhost:8000/`
- **Local Swagger UI**: `http://localhost:8000/docs`
- **Local ReDoc**: `http://localhost:8000/redoc`
- **Health Check**: `http://localhost:8000/health`

### Production / Cloud Deployment (`Docker`, `Railway`, `Render`)
- **Docker Compose (API + MySQL 8.0)**:
  ```bash
  docker compose up --build -d
  ```
- **Railway / Render**: Ready via `Dockerfile`, `railway.toml`, `render.yaml`, and `scripts/entrypoint.py` (automatically waits for MySQL, runs `alembic upgrade head`, seeds optional demo courses/admin, and normalizes `mysql://` URLs to `mysql+pymysql://`).

---

## 14. API Endpoints

### System
| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Public | Application and database connectivity check |

### Authentication (`/api/v1/auth`)
| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | Public | Atomically register student profile + student user (rejects `admin` role with `403`) |
| `POST` | `/api/v1/auth/login` | Public | Authenticate via username or email and receive JWT |
| `GET` | `/api/v1/auth/me` | Authenticated | View current user profile (and linked student/course if applicable) |

### Courses (`/api/v1/courses`)
| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/courses` | Admin | Create a course |
| `GET` | `/api/v1/courses` | Admin / Student | List courses with enrollment counts, search, sorting, pagination |
| `GET` | `/api/v1/courses/{course_id}` | Admin / Student | Retrieve course details with enrollment count |
| `GET` | `/api/v1/courses/{course_id}/students` | Admin | Retrieve course with all enrolled students |
| `GET` | `/api/v1/courses/stats/enrollment` | Admin | Aggregated enrollment statistics across all courses |
| `PUT` | `/api/v1/courses/{course_id}` | Admin | Update course details |
| `DELETE` | `/api/v1/courses/{course_id}` | Admin | Safely delete course (`409` if students are enrolled) |

### Students (`/api/v1/students`)
| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/students` | Admin | Register student with assigned course (and optional login account) |
| `GET` | `/api/v1/students` | Admin | List students with course details, search, `course_id` filter, pagination, sorting |
| `GET` | `/api/v1/students/{student_id}` | Admin or Owner | View student details with full course info (`403` for other students) |
| `PUT` | `/api/v1/students/{student_id}` | Admin | Update student profile without changing course |
| `PATCH` | `/api/v1/students/{student_id}/course` | Admin | Safely reassign student to another course |
| `DELETE` | `/api/v1/students/{student_id}` | Admin | Safely delete student without affecting course or siblings (or pass `?restrict_if_enrolled=true` to return `409` if enrolled) |

---

## 15. Authentication Instructions

### Web Dashboard (`http://localhost:8000/`)
- **Admin Login**: On the **Sign In** tab, select **Admin Login** under *Login Portal Role* and sign in with your administrator credentials (created via `scripts/create_admin.py`, e.g., `admin`). Opens the full Admin Workspace.
- **Student Login**: Select **Student Login** under *Login Portal Role* and sign in with any registered student's `username` or `email` and `password` (or create an account on the **Student Registration** tab). Opens the personal Student Portal.

### API / Swagger UI (`http://localhost:8000/docs`)
1. Authenticate via `POST /api/v1/auth/login` using your `username` (or `email`) and `password`.
2. Copy the returned `access_token`.
3. Include the header `Authorization: Bearer <access_token>` on protected requests (or click **Authorize** in Swagger UI and paste the token).

---

## 16. Testing Instructions

Run the complete automated test suite using an isolated test database:

```bash
# Default isolated SQLite test DB (with foreign key constraints enabled):
pytest

# Or run directly against an isolated MySQL test database:
# Windows PowerShell:
$env:TEST_DATABASE_URL="mysql+pymysql://educore_user:your_strong_password@localhost:3306/educore_test_db?charset=utf8mb4"
pytest --cov=app --cov-report=term-missing
```

Test markers:
- `pytest -m positive` – Positive functional flows
- `pytest -m negative` – Validation and error handling
- `pytest -m authz` – Role-based access control & ownership isolation
- `pytest -m database` – Foreign keys, unique/check constraints, and transaction rollback
- `pytest -m edge` – Empty states, pagination bounds, repeated deletes, and concurrency

---

## 17. Sample API Requests and Responses

### Create Course (`POST /api/v1/courses`)
**Request:**
```json
{
  "course_name": "Backend Engineering with FastAPI",
  "course_code": "CS-BE-101",
  "course_duration": 6,
  "duration_unit": "months",
  "description": "REST APIs, SQLAlchemy ORM, MySQL, JWT auth, and testing."
}
```
**Response (`201 Created`):**
```json
{
  "course_id": 1,
  "course_name": "Backend Engineering with FastAPI",
  "course_code": "CS-BE-101",
  "course_duration": 6,
  "duration_unit": "months",
  "description": "REST APIs, SQLAlchemy ORM, MySQL, JWT auth, and testing.",
  "enrolled_students_count": 0,
  "created_at": "2026-12-10T12:00:00",
  "updated_at": "2026-12-10T12:00:00"
}
```

### Register Student (`POST /api/v1/students`)
**Request:**
```json
{
  "full_name": "Aarav Sharma",
  "email": "aarav.sharma@educore.example.com",
  "phone": "+919876543210",
  "date_of_birth": "2002-05-14",
  "address": "42 Residency Road, Pune",
  "course_id": 1
}
```
**Response (`201 Created`):**
```json
{
  "student_id": 1,
  "full_name": "Aarav Sharma",
  "email": "aarav.sharma@educore.example.com",
  "phone": "+919876543210",
  "date_of_birth": "2002-05-14",
  "address": "42 Residency Road, Pune",
  "course_id": 1,
  "course": {
    "course_id": 1,
    "course_name": "Backend Engineering with FastAPI",
    "course_code": "CS-BE-101",
    "course_duration": 6,
    "duration_unit": "months",
    "description": "REST APIs, SQLAlchemy ORM, MySQL, JWT auth, and testing."
  },
  "created_at": "2026-12-10T12:05:00",
  "updated_at": "2026-12-10T12:05:00"
}
```

### Standardized Error Response (`409 Conflict`)
```json
{
  "success": false,
  "error": {
    "code": "CONFLICT",
    "message": "Cannot delete course 'CS-BE-101' because 1 student(s) are currently enrolled. Reassign or remove enrolled students first.",
    "status_code": 409,
    "path": "/api/v1/courses/1",
    "timestamp": "2026-12-10T12:10:00+00:00"
  }
}
```

---

## 18. Swagger, Frontend, and Postman Verification

- **Postman Collection**: Import `postman/EduCore.postman_collection.json` into Postman and run requests in sequence (Admin Login -> Create Course -> Create Student -> Reassign/Stats).
- **Automated MySQL Test Suite**: All **53** Pytest cases (API, RBAC, MySQL constraints, stored procedures, edge cases, concurrency, and frontend routes) pass against `educore_test_db` on MySQL 8.0.41 (`88%` coverage).
- **All Live Operation Screenshots (`output/` folder)**:
  1. **Login Portal (Admin / Student Role Selection)**: [01_login_portal_admin_student_selector.png](output/01_login_portal_admin_student_selector.png)
  2. **Admin Dashboard & Create Course**: [02_admin_dashboard_and_create_course.png](output/02_admin_dashboard_and_create_course.png)
  3. **Admin View Course Enrolled Students**: [03_admin_course_enrolled_students.png](output/03_admin_course_enrolled_students.png)
  4. **Admin Students List & Course Registration**: [04_admin_students_list_with_courses.png](output/04_admin_students_list_with_courses.png)
  5. **Admin Update Student & Reassign Course**: [05_admin_update_and_reassign_course.png](output/05_admin_update_and_reassign_course.png)
  6. **Admin Restricted Student Deletion (`409 Conflict`)**: [06_admin_restrict_enrolled_delete_409.png](output/06_admin_restrict_enrolled_delete_409.png)
  7. **Student Login Portal & Assigned Course**: [07_student_login_portal_and_course.png](output/07_student_login_portal_and_course.png)
  8. **Swagger UI — Students API (`200 OK`)**: [08_swagger_ui_students_api_200.png](output/08_swagger_ui_students_api_200.png)
  9. **Swagger UI — Student RBAC Enforcement (`403 Forbidden`)**: [09_swagger_ui_student_rbac_403.png](output/09_swagger_ui_student_rbac_403.png)
  10. **Swagger UI — Enrollment Statistics (`200 OK`)**: [10_swagger_ui_enrollment_stats_200.png](output/10_swagger_ui_enrollment_stats_200.png)
  11. **Live Railway Cloud Production Deployment**: [11_live_railway_production_deployment.png](output/11_live_railway_production_deployment.png)

  ![EduCore Login Role Selection](output/01_login_portal_admin_student_selector.png)

  ![EduCore Admin Workspace Dashboard](output/02_admin_dashboard_and_create_course.png)

  ![EduCore Student Portal](output/07_student_login_portal_and_course.png)

  ![Swagger UI Live API Execution](output/08_swagger_ui_students_api_200.png)

---

## 19. Future Enhancements

- Refresh token rotation and token revocation blocklist (Redis).
- Course prerequisites, multi-course enrollment (many-to-many junction table), and term/cohort scheduling.
- CSV/PDF enrollment report exports and asynchronous email notifications on enrollment or course reassignment.
- Docker Compose configuration for one-command FastAPI + MySQL startup.
