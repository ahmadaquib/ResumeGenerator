# 📊 Resume Generator (Python & FastAPI)

A modern, high-performance, stateless web application stack that allows users to create, synchronize, customize, and export professional resumes. This project was fully migrated from a legacy PHP/Apache/MySQL architecture to a robust, clean, and modular Python ecosystem.

---

## 🛠️ Technology Stack & Core Layers

| Layer | Technologies Used | Key Purpose |
|:---|:---|:---|
| **API Backend** | FastAPI, Uvicorn, Python 3.10+ | Fast, stateless, asynchronous REST API serving JSON endpoints and interactive OpenAPI docs. |
| **Database ORM** | SQLAlchemy 2.0, PostgreSQL | Relational database mapping using modern DeclarativeBase style models and connection pooling. |
| **Telemetry UI** | Streamlit, Plotly, Pandas | Live business analytics dashboard showing user signups, customization trends, and ATS scores. |
| **PDF Compiler** | WeasyPrint, Jinja2 | Renders print-perfect, vector-based A4 PDF resumes using HTML templates and print-CSS layouts. |
| **Dependency Manager** | `uv` (by Astral) | Ultra-fast Cargo-based dependency resolver and virtual environment manager. |
| **Testing Engine** | pytest, TestClient, HTTPX | In-memory SQLite integration tests for the main flows (auth, resume CRUD, customization, ATS scoring, uploads). |

---

## ✨ Features & Architecture Highlights

* **Secure Authentication Flow**: Native `bcrypt` password hashing (bypassing legacy `passlib` wrapper conflicts under Python 3.14). JWT token generation handles Access, Refresh, and scoped Reset permissions.
* **OTP Password Reset**: Implements a dedicated `password_resets` table storing a hashed verification code valid for 10 minutes. Successful verification returns a short-lived scoped reset JWT to protect the update endpoint.
* **Atomically Synced Resume Data**: Complex nested tables (Education, Experience, Skills) are synchronized via a single `PUT /api/resumes/{slug}` endpoint using an ID-matching replacement engine.
* **ATS Score Check & AI Recommendations**: Evaluates field completeness and content depth (rule-based) with optional OpenAI API hooks to request career writing suggestions.
* **PDF Compilation**: Employs dynamic layout rendering via WeasyPrint. The module is lazily loaded on-demand, preventing system crashes if the host lacks the GObject system libraries.
* **Live Customization Settings**: Custom fonts (Google Fonts) and background tile selections are validated against strict Pydantic Whitelist Enums.
* **Profile Image Upload**: Upload personal profile photos (JPEG/PNG with file size checks and magic bytes verification) to render beautifully in the exported PDF layout.
* **Resume Privacy Controls**: Toggle visibility via `is_public` (boolean). Access to private resumes is securely restricted to the owner's authenticated token.
* **Auth Rate Limiting**: In-memory IP rate limiter protecting `/login`, `/refresh`, and `/forgot-password` endpoints to defend against brute force attempts.

---

## 📁 Repository Directory Inventory

```text
ResumeGenerator/
│
├── run.py                      # FastAPI Uvicorn reload server runner
├── pyproject.toml              # Unified package dependency settings (uv-managed)
├── .env                        # Local database credentials and keys (gitignored)
├── .env.example                # Local environment setup template
├── .gitignore                  # Exclusions for .venv, uv, uploads, and pytest caches
├── README.md                   # Setup, verification, and codebase index
│
├── app/                        # Main Python source package
│   ├── __init__.py
│   │
│   ├── database/               # Relational Database Mapping Layer
│   │   ├── __init__.py
│   │   ├── database.py         # Connection pooling engine, Base, and get_db dependency
│   │   ├── models.py           # SQLAlchemy tables (User, Resume, Skill, etc.)
│   │   └── schemas.py          # Pydantic data schemas & Whitelist customization Enums
│   │
│   ├── backend/                # API Application Core Layer
│   │   ├── __init__.py
│   │   ├── main.py             # FastAPI App creation, static mounts & startup hooks
│   │   ├── security.py         # JWT tokens & native direct bcrypt password hashing
│   │   ├── llm_service.py      # OpenAI text-suggestions integration (env-gated)
│   │   ├── templates/          # WeasyPrint Jinja layout templates
│   │   │   └── resume_pdf.html # HTML A4 print-optimized styling template
│   │   └── routers/            # API Route endpoints
│   │       ├── __init__.py
│   │       ├── auth.py         # User credentials, JWT reissue, and OTP verify
│   │       ├── resumes.py      # Resume metadata CRUD, cloning, and PDF export
│   │       ├── uploaded_resumes.py # Resume uploads, file size limits & signature validation
│   │       ├── customization.py    # Background tile and Google Font patching
│   │       └── ats.py          # Completeness scoring & LLM suggestions
│   │
│   ├── frontend/               # Analytics Telemetry Layer
│   │   ├── __init__.py
│   │   └── dashboard.py        # Streamlit Plotly metrics portal
│   │
│   └── static/                 # Served Assets
│       └── tiles/              # 23 custom background tile PNGs
│
└── tests/                      # Automated Integration Test Suite
    ├── __init__.py
    └── test_api.py             # pytest suite using SQLite-in-memory Mock DB
```

---

## 🗃️ Database Schema

The PostgreSQL schema is represented below. On application startup, tables are dynamically created via `Base.metadata.create_all` inside the FastAPI lifespan handler.

```mermaid
erDiagram
    users ||--o{ resumes : "has many"
    users ||--o{ uploaded_resumes : "has many"
    users ||--o{ password_resets : "has resets"
    resumes ||--o{ educations : "has many"
    resumes ||--o{ experiences : "has many"
    resumes ||--o{ skills : "has many"

    users {
        int id PK
        varchar email_id
        varchar full_name
        varchar password
    }

    resumes {
        int id PK
        int user_id FK
        varchar full_name
        varchar email_id
        varchar resume_title
        varchar mobile_no
        varchar dob
        varchar gender
        varchar religion
        varchar nationality
        varchar marital_status
        varchar hobbies
        varchar languages
        text address
        text objective
        varchar slug
        varchar background
        varchar font
        varchar profile_image
        boolean is_public
        int last_ats_score
        timestamp created_at
        timestamp updated_at
    }

    educations {
        int id PK
        int resume_id FK
        varchar course
        varchar institute
        varchar started
        varchar ended
    }

    experiences {
        int id PK
        int resume_id FK
        varchar position
        varchar company
        text job_desc
        varchar started
        varchar ended
    }

    skills {
        int id PK
        int resume_id FK
        text skill
    }

    uploaded_resumes {
        int id PK
        int user_id FK
        varchar resume_title
        varchar file_path
        varchar file_type
        varchar slug
        varchar background
        varchar font
        timestamp created_at
        timestamp updated_at
    }

    password_resets {
        int id PK
        int user_id FK
        varchar otp_hash
        timestamp expires_at
    }
```

---

## 🚀 Setup & Execution Guide

Ensure you have [uv](https://github.com/astral-sh/uv) installed.

### 1. Synchronize Dependencies
Generate your local virtual environment and install all packages:
```bash
# Installs core and dev packages in .venv
uv sync --all-extras
```

### 2. Configure Environment Parameters
Create your local environment settings:
```bash
cp .env.example .env
```
Open `.env` and adjust the variables (such as `DATABASE_URL` and `DASHBOARD_PASSWORD`).

### 3. Launch FastAPI Backend
```bash
uv run python run.py
```
*The service starts on [http://localhost:8000](http://localhost:8000). Load `/docs` to review and trigger interactive API requests.*

### 4. Launch Streamlit Analytics Dashboard
```bash
uv run streamlit run app/frontend/dashboard.py
```
*Access the metrics portal at [http://localhost:8501](http://localhost:8501). Log in using the password set in `DASHBOARD_PASSWORD` (default: `adminsecretpassword`).*

### 5. Run Automated Tests
Execute the integration test suite:
```bash
uv run pytest -v
```
All tests run against a mock database (SQLite in-memory) and should pass successfully.
