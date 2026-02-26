# 🐾 Paws Pal Backend

[![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=flat&logo=fastapi)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?style=flat&logo=postgresql)](https://www.postgresql.org/)
[![Firebase](https://img.shields.io/badge/Firebase-FFCA28?style=flat&logo=firebase)](https://firebase.google.com/)
[![AWS S3](https://img.shields.io/badge/AWS_S3-232F3E?style=flat&logo=amazon-aws)](https://aws.amazon.com/s3/)
[![Alembic](https://img.shields.io/badge/Alembic-F04028?style=flat)](https://alembic.sqlalchemy.org/)

**Paws Pal Backend** is the high-performance RESTful API powering the Paws Pal ecosystem. It connects Pet Owners with Service Providers (Vets, Groomers, Sitters), managing everything from user authentication to complex pet health records and appointment scheduling.

---

## 🚀 Key Features

### 🔐 Advanced Authentication
*   **Role-Based Access Control (RBAC)**: Distinct permissions for `pet_owner`, `service_provider`, and `admin`.
*   **Firebase Integration**:
    *   **Phone Auth**: Primary login method for mobile users.
    *   **Google OAuth**: Seamless social login.
    *   **Smart Fallback**: Handles missing emails or phone numbers gracefully.
*   **JWT Security**: Stateless session management with access and refresh tokens.

### � Pet Management System
*   **Comprehensive Profiles**: Demographics, habits, dietary needs, and behavioral tags.
*   **Vaccination Tracking**:
    *   **Timeline View**: Full history of vaccinations with dates and providers.
    *   **Proof Upload**: Secure S3 uploads for vaccination certificates.
    *   **Smart Validation**: Checks against species-specific vaccination roadmaps.

### �‍⚕️ Service Provider Platform
*   **Professional Profiles**: Detailed bios, service listings, and gallery uploads.
*   **Availability Management**: Calendar and scheduling logic.
*   **Service Catalog**: Customizable services (Grooming, Checkups, Sitting).

### 🛡️ Admin Dashboard
*   **Deep Insights**: View full user hierarchies and activity logs.
*   **Smart Toggle**: Instant ban/unban capabilities for moderation.
*   **Data Aggregation**: Real-time stats on user registrations and platform usage.

### ☁️ Cloud Infrastructure
*   **AWS S3**: Secure, scalable storage for pet photos, documents, and medical records.
*   **CloudFront**: CDN integration for blazing-fast image delivery.

---

## 📂 Project Structure

```bash
paws_pal_backend/
├── alembic/                  # Database migration scripts
│   └── versions/             # Version history of migrations
├── app/
│   ├── authentication/       # Auth module (Login, Register, JWT)
│   │   ├── crud.py
│   │   ├── models.py
│   │   ├── router.py
│   │   └── schemas.py
│   ├── pet_owners/           # Pet Owner & Pet Profile management
│   │   ├── crud.py
│   │   ├── models.py
│   │   ├── router.py
│   │   └── schemas.py
│   ├── service_providers/    # Provider profiles & settings
│   │   ├── crud.py
│   │   ├── models.py
│   │   ├── router.py
│   │   └── schemas.py
│   ├── services/             # Service catalog (e.g. Grooming packages)
│   │   ├── crud.py
│   │   ├── models.py
│   │   ├── router.py
│   │   └── schemas.py
│   ├── vaccinations/         # Vaccination logic & roadmaps
│   │   ├── crud.py
│   │   └── ...
│   ├── s3_uploads/           # Media handling (Uploads, Presigned URLs)
│   ├── config/               # App configuration (DB, Settings, Firebase)
│   ├── core/                 # Core dependencies (Permissions, Security)
│   ├── utils/                # Helper utilities
│   └── main.py               # Application entry point
├── tests/                    # Unit and integration tests
├── .env.example              # Template for environment variables
├── requirements.txt          # Python dependencies
└── alembic.ini               # Alembic configuration
```

---

## 🛠️ Prerequisites

*   **Python 3.10+**
*   **PostgreSQL 14+**
*   **Firebase Project** (with Auth enabled)
*   **AWS S3 Bucket** (for media storage)

## 📥 Installation & Run

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/your-org/paws_pal_backend.git
    cd paws_pal_backend
    ```

2.  **Create and activate virtual environment:**
    ```bash
    python -m venv benv
    # Windows
    .\benv\Scripts\activate
    # Mac/Linux
    source benv/bin/activate
    ```

3.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

4.  **Run Database Migrations:**
    ```bash
    python -m alembic upgrade head
    ```

5.  **Start Dev Server:**
    ```bash
    uvicorn app.main:app --reload
    ```
    API will be available at `http://localhost:8000`

---

## 📚 API Documentation

Once the server is running, visit **Swagger UI** for interactive documentation:
👉 **http://localhost:8000/docs**

### 🔑 Critical Endpoints

#### Authentication (`/authentication`)
*   `POST /firebase-register`: Register using a Firebase Token (Supports Phone/Email).
*   `POST /firebase-login`: Exchange Firebase token for Backend JWT.
*   `POST /refresh-token`: Get new access token.

#### Pet Owners (`/pet_owners`)
*   `GET /info/{pet_id}`: **Full Pet Profile** (Includes vaccinations & media).
*   `POST /create`: Create a new pet profile.
*   `GET /admin/owners/{user_id}`: **[Admin]** View full owner dossier.

#### Service Providers (`/service_providers`)
*   `GET /admin/list`: **[Admin]** Paginated list of all providers.
*   `POST /admin/{sp_id}/toggle-active`: **[Admin]** Ban/Unban provider.

#### S3 Uploads (`/s3_uploads`)
*   `POST /generate-presigned-url`: Request a secure URL to upload images directly to S3.

---

## 🗃️ Database Management

We use **Alembic** for schema migrations.

*   **Create a new migration** (after changing models):
    ```bash
    python -m alembic revision -m "description_of_change"
    ```
    *This generates a script in `alembic/versions/`.*

*   **Apply migrations**:
    ```bash
    python -m alembic upgrade head
    ```

*   **Revert last migration**:
    ```bash
    python -m alembic downgrade -1
    ```

---

## 🐞 Troubleshooting

| Issue | Solution |
| :--- | :--- |
| **`ConfigValidationError`** | Check your `.env` file. Ensure `FIREBASE_SERVICE_ACCOUNT` is a valid JSON usage. |
| **`Connection Refused`** | Ensure PostgreSQL is running and `DATABASE_URL` is correct. |
| **`Auth Missing`** | Most endpoints require `Authorization: Bearer <token>`. Login first to get a token. |
| **`Method Not Allowed`** | Check if you are sending the correct HTTP method (GET vs POST). |

---

## 🤝 Contributing

1.  Fork the repo.
2.  Create a feature branch: `git checkout -b feature/amazing-feature`.
3.  Commit changes: `git commit -m 'Add amazing feature'`.
4.  Push to branch: `git push origin feature/amazing-feature`.
5.  Open a Pull Request.

---

**© 2026 Paws Pal Inc.**
