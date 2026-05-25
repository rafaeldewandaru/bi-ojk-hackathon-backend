## Overview

Originally built for the BI–OJK Hackathon, EksporBot is a Django REST API backend for an AI-powered export consultancy platform. It handles the user authentication, saldo (credit) management, and API key issuance. It also acts as proxy to forward user questions to an external n8n workflow where a RAG pipeline (GPT-4.1 + Pinecone) answers queries about Indonesian export regulations, HS code harmonization, and related legal documents.

---

**Contributors:** 
- Rafael Bismo Dewandaru
- Lim Bodhi Wijaya
- Eudora Vanya Lindsay
- Leonita Cecilia


---

### Features

- JWT-based user authentication (register, login, token refresh)
- Saldo (credit balance) system for users top up and spend credits per chatbot request
- API key management for programmatic chatbot access
- Dynamic per-request pricing configurable by admins
- File upload support: PNG, JPG, JPEG, PDF (max 5 MB / 15 pages for PDFs)
- Forwards questions and files to n8n webhook; deducts saldo only on successful AI response
- Swagger / ReDoc API documentation via drf-spectacular
- Dockerized with Gunicorn

---

### Architecture

The backend exposes REST API endpoints and delegates all AI processing to an external n8n workflow.

```
  Client App / External systems (via API key Authentication)
          ↓
  Django REST API  (this repo)
          ↓
  Business Logic (auth, saldo check, file validation)
          ↓
  n8n Webhook Trigger (CHATBOT_WEBHOOK_URL)
          ↓
  n8n RAG Workflow (GPT-4.1 + Pinecone vector DB + Tesseract OCR)
          ↓
  AI Response returned to client
```

**Important:** The n8n workflow is external and is **not included in this repository**. You must configure your own n8n instance and set the webhook URL in your environment.

---

### Tech Stack

| Layer | Technology |
|---|---|
| Framework | Django 5.2 + Django REST Framework |
| Auth | JWT via `djangorestframework-simplejwt` |
| Database | PostgreSQL (via `psycopg2`) |
| API Docs | drf-spectacular (Swagger / ReDoc) |
| HTTP Client | `requests` (webhook calls to n8n) |
| PDF Parsing | PyPDF2 |
| WSGI Server | Gunicorn |
| Container | Docker + Docker Compose |
| CI/CD | GitHub Actions → Docker Hub → VM SSH deploy |

---

### Project Structure

```
bi-ojk-backend/
├── eksporbot/              # Django project core
│   ├── settings.py         # Configuration and environment loading
│   ├── urls.py             # Root URL dispatcher + Swagger routes
│   ├── middleware.py       # Swagger access control middleware
│   └── utils.py            # BaseAPIView and custom exception handler
├── authentication/         # User accounts and saldo
│   ├── models.py           # Custom User model with saldo field
│   ├── views.py            # Register, Login, Refresh, Profile, Saldo, TopUp
│   └── urls.py
├── chatbot/                # API keys and chatbot proxy
│   ├── models.py           # APIKey, PricingSetting
│   ├── views.py            # RegisterKey, FetchKeys, DeleteKey, Ask, Pricing
│   └── urls.py
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── production.env.example
```

---

### Installation

#### 1. Clone the repository

```bash
git clone <repo-url>
```

#### 2. Create a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate  
```

#### 3. Install dependencies

```bash
pip install -r requirements.txt
```

#### 4. Configure environment variables

Copy the example file and fill in your values:

```bash
production.env.example
```

Edit `.env`, at minimum set these required variables:

```env
SECRET_KEY=your-django-secret-key
PGDATABASE=eksporbot_db
PGUSER=postgres
PGPASSWORD=yourpassword
PGHOST=localhost
PGPORT=5432
CHATBOT_WEBHOOK_URL=https://your-n8n-instance.com/webhook/chatbot
```

---

### Database Setup

Run migrations:

```bash
python manage.py migrate
```

Create an admin user:

```bash
python manage.py createsuperuser
```

---

### Running the Server

**Development:**

```bash
python manage.py runserver
```

**Docker Compose:**

```bash
docker-compose up --build
```

The API will be available at `http://localhost:8000`.

---

### API Documentation

Interactive Swagger UI is available at `/api/docs/` and ReDoc at `/api/redoc/` when `ENABLE_SWAGGER=True`.

---

#### Authentication

##### Register

```http
POST /api/auth/register/
Content-Type: application/json

{
  "name": "string",
  "email": "string",
  "password": "string"
}
```

```json
{
  "status": 201,
  "message": "Account created",
  "timestamp": "...",
  "data": { "id": "uuid", "email": "...", "name": "...", "date_joined": "..." }
}
```

##### Login

```http
POST /api/auth/login/
Content-Type: application/json

{
  "email": "string",
  "password": "string"
}
```

```json
{
  "status": 200,
  "message": "Login successful",
  "timestamp": "...",
  "data": { "access": "...", "refresh": "..." }
}
```

##### Refresh Token

```http
POST /api/auth/refresh/
Content-Type: application/json

{ "refresh": "string" }
```

##### Get Profile

```http
GET /api/auth/profile/
Authorization: Bearer {access}
```

##### Get Saldo

```http
GET /api/auth/saldo/
Authorization: Bearer {access}
```

##### Top Up Saldo

```http
POST /api/auth/saldo/topup/
Authorization: Bearer {access}
Content-Type: application/json

{ "amount": 10000 }
```

---

#### API Key Management

API keys are used to authenticate chatbot requests without exposing the user's JWT token. Keys expire after 6 months.

##### Create Key

```http
POST /api/chatbot/keys/register/
Authorization: Bearer {access}
Content-Type: application/json

{ "name": "my-key" }
```

```json
{
  "status": 201,
  "message": "Key registered",
  "data": {
    "id": "uuid", "key": "40-char-string", "name": "my-key",
    "active": true, "expiry": "...", "created_at": "..."
  }
}
```

##### List Keys

```http
GET /api/chatbot/keys/all/
Authorization: Bearer {access}
```

##### Delete Key

```http
POST /api/chatbot/keys/delete/
Authorization: Bearer {access}
Content-Type: application/json

{ "name": "my-key" }
```

---

#### Chatbot

##### Ask

Sends a question (and optionally a file) to the AI via n8n. Saldo is only deducted when the n8n workflow returns a successful response.

```http
POST /api/chatbot/ask/
X-API-Key: {api_key}
Content-Type: multipart/form-data

question=What are the export requirements for textiles?
file=<optional PNG / JPG / JPEG / PDF, max 5 MB / 15 pages>
```

```json
{
  "status": 200,
  "message": "Success",
  "data": {
    "response": { "answer": "..." },
    "saldo_info": "Saldo berhasil dipotong 2000. Sisa saldo: 8000",
    "webhook_success": true
  }
}
```

**Error responses:** `400` missing key · `401` invalid key · `402` insufficient saldo · `415` unsupported file type · `502` n8n unreachable · `504` n8n timeout

---

#### Pricing

##### Get Current Price (public)

```http
GET /api/chatbot/pricing/
```

##### Set Price (admin only)

```http
POST /api/chatbot/pricing/
Authorization: Bearer {access}   # must be is_staff=True
Content-Type: application/json

{ "request_price": 3000, "description": "Optional reason" }
```

---

### n8n Integration

This project communicates with an external n8n workflow through a configurable webhook URL.

**Required setup:**

1. Create an n8n instance and build a RAG workflow (GPT-4.1 + Pinecone + Tesseract OCR)
2. Expose a webhook endpoint in n8n
3. Set the URL in your `.env`:

```env
CHATBOT_WEBHOOK_URL=https://your-n8n-instance.com/webhook/chatbot
```

The backend forwards the user's `question`, `file_type`, and `user_id` as `multipart/form-data`, along with any uploaded files. The n8n workflow is intentionally excluded from this repository.

---

### Environment Variables

| Variable | Description | Default |
|---|---|---|
| `SECRET_KEY` | Django secret key | — (required) |
| `DEBUG` | Enable debug mode | `False` |
| `ALLOWED_HOSTS` | Comma-separated allowed hosts | `*` |
| `PGDATABASE` | PostgreSQL database name | — (required) |
| `PGUSER` | PostgreSQL username | — (required) |
| `PGPASSWORD` | PostgreSQL password | — (required) |
| `PGHOST` | PostgreSQL host | — (required) |
| `PGPORT` | PostgreSQL port | `5432` |
| `CHATBOT_WEBHOOK_URL` | n8n webhook URL | — (required) |
| `ENABLE_SWAGGER` | Enable Swagger UI | `True` |
| `SWAGGER_REQUIRE_AUTH` | Protect Swagger with basic auth | `False` |
| `SWAGGER_USERNAME` | Swagger basic auth username | `admin` |
| `SWAGGER_PASSWORD` | Swagger basic auth password | `swagger123` |
| `SWAGGER_SERVER_URL` | Override server URL in Swagger | relative `/` |
| `CORS_ALLOWED_ORIGINS` | Comma-separated allowed CORS origins | — |
| `CSRF_TRUSTED_ORIGINS` | Comma-separated CSRF trusted origins | — |
| `REDIS_URL` | Redis URL (for caching) | — |
| `JWT_ACCESS_LIFETIME_MINUTES` | Access token TTL in minutes | `60` |
| `JWT_REFRESH_LIFETIME_DAYS` | Refresh token TTL in days | `7` |
| `ANON_RATE_LIMIT` | Rate limit for anonymous users | `100/hour` |
| `USER_RATE_LIMIT` | Rate limit for authenticated users | `1000/hour` |
