# Farm Assistant Unified API Gateway

A production-ready FastAPI backend and precision agriculture platform. It unifies daily operation scheduling, crop recommendations, crop calendars, and leaf pathology predictions into a single, cohesive **Modular Monolith** architecture.

Designed for scalability, ease of deployment on **Render**, and offline reliability, it uses structured logging, Pydantic settings, header-only API key authentication, and database-free caching primed directly from Appwrite.

---

## Architecture Overview

The system follows **Clean Layered Architecture** principles:
- **Presentation Layer (`app/api/`)**: Validates HTTP requests, handles API header keys, and routes calls using consolidated APIRouters.
- **Business Logic Layer (`app/services/`)**: Implements GDD simulations, fuzzy-logic scoring rules, and coordinates ML models.
- **Data Access Layer (`app/repositories/`)**: Interfaces with the Appwrite SDK and manages RAM caching.
- **ML Logic Layer (`app/ml/`)**: Isolates PyTorch MobileNetV2 architecture loading and CPU prediction pipelines.
- **Cross-Cutting Concerns (`app/core/`)**: Houses configurations, custom middlewares, exceptions, and rotating logging handlers.

---

## Folder Structure

```
.
├── app/
│   ├── main.py                  # API Root Entry Point
│   ├── core/                    # Global configurations & handlers
│   │   ├── config.py            # Pydantic Settings
│   │   ├── constants.py         # Static ML labels
│   │   ├── exceptions.py        # Centralized exceptions
│   │   ├── logging.py           # Console & Rotating File logger
│   │   ├── middleware.py        # CORSMiddleware, timings, CSP headers
│   │   └── security.py          # X-API-Key extraction
│   ├── api/                     # Presentation Layer
│   │   ├── dependencies.py      # Dependency injections
│   │   ├── router.py            # Main routing consolidate
│   │   └── routers/             # Endpoint routers
│   ├── services/                # Business Logic Layer
│   │   ├── daily_ops.py         # Agronomic rules & Groq LLM checklist
│   │   ├── plant_advice.py      # Fuzzy crop recommendation
│   │   ├── plant_pathology.py   # Pathology diagnosis coordinator
│   │   ├── plant_planner.py     # Cumulative Growing Degree Day model
│   │   └── environment.py       # Weather, Soil, Geocoder API integrations
│   ├── repositories/            # Data Access Layer
│   │   └── appwrite.py          # Appwrite client & cache priming
│   ├── schemas/                 # Request/Response Validation (Pydantic)
│   │   ├── common.py            # Standard Envelope Response
│   │   ├── daily_ops.py
│   │   ├── plant_advice.py
│   │   ├── plant_pathology.py
│   │   └── plant_planner.py
│   ├── ml/                      # Machine Learning Logic
│   │   ├── disease_classifier.py# MobileNetV2 lazy loader & CPU inference
│   │   └── model_assets/        # PyTorch model weights (.pth)
│   ├── templates/               # Jinja2 HTML templates
│   │   └── index.html           # Gateway landing page UI
│   └── static/                  # CSS styling assets
│       └── style.css
├── tests/                       # Automated Pytest Suite
│   ├── conftest.py              # Offline MagicMocks
│   ├── test_auth.py             # Security tests
│   ├── test_health.py           # Health indicators tests
│   ├── test_services.py         # Business logic tests
│   └── test_ml.py               # Model loading tests
├── Dockerfile                   # Multi-stage production container
├── docker-compose.yml           # Dev environment hot reloading setup
├── render.yaml                  # Render Blueprint deployment spec
├── pyproject.toml               # uv configuration & dependency list
└── uv.lock                      # uv lockfile
```

---

## Environment Variables

Copy `.env.example` to `.env` and fill in the values:

```bash
# Appwrite
APPWRITE_ENDPOINT=https://sgp.cloud.appwrite.io/v1
APPWRITE_PROJECT_ID=your_project_id
APPWRITE_API_KEY=your_appwrite_api_key
APPWRITE_DATABASE_ID=your_database_id

# Collection IDs
APPWRITE_ECOCROP_COLLECTION_ID=ecocrop_collection
APPWRITE_PLANT_COLLECTION_ID=plant_collection
APPWRITE_PATHOLOGY_COLLECTION_ID=disease_profiles_collection
APPWRITE_BASELINE_COLLECTION_ID=baseline_duration_collection

# Groq LLM API
GROQ_API_KEY=your_groq_api_key

# Gateway Security
API_KEY=your_secure_gateway_api_key

# Optional Server Settings
HOST=0.0.0.0
PORT=8000
LOG_LEVEL=INFO
LOG_FILE=logs/app.log
MODEL_PATH=app/ml/model_assets/mobilenetv2_plant.pth
DEBUG=False
```

---

## Installation & Running Locally

1. **Prerequisites**: Python 3.12+ (managed by `uv`).
2. **Clone the Repo & Install Dependencies**:
   ```bash
   uv sync
   ```
3. **Run Server**:
   ```bash
   uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
4. **Access Gateway Dashboard**: Open your browser at `http://localhost:8000/`.

---

## Docker & Docker Compose

### Building and Running the Docker Image
```bash
docker build -t farming-assistant-api .
docker run -p 8000:8000 --env-file .env farming-assistant-api
```

### Developing Locally with Docker Compose (Hot Reloading)
```bash
docker compose up --build
```
This mounts your source directory inside the container, allowing code changes to reload the dev server instantly.

---

## API Authentication

All protected endpoints require authorization headers:
```http
X-API-Key: your_secure_gateway_api_key
```
Authentication checks are performed at the gateway registry level, raising a `401 Unauthorized` if headers are missing, and a `403 Forbidden` if the key is incorrect. Security interactive overrides and URL query key exposures are disabled.

---

## API Endpoint Details & Examples

### 1. Daily Operations Planning
- **Route**: `POST /daily-ops/api/v1/daily-plan`
- **Request Body**:
  ```json
  {
    "lat": 36.62,
    "lon": -121.55,
    "crop_state": {
      "name": "Tomato",
      "stage": "Vegetative Growth"
    },
    "raw_db_logs": [
      { "task_type": "Irrigation", "date": "2026-07-08" }
    ]
  }
  ```

### 2. Crop Recommendations (Fuzzy Advice)
- **Route**: `POST /plant-advice/api/v1/recommend`
- **Request Body**:
  ```json
  {
    "lat": 36.62,
    "lon": -121.55
  }
  ```

### 3. GDD Crop Calendar Generation
- **Route**: `POST /plant-planner/api/v1/generate_calendar`
- **Request Body**:
  ```json
  {
    "crop_id": 1379,
    "start_date_str": "2026-04-12",
    "lat": 36.62,
    "lon": -121.55
  }
  ```

### 4. Leaf Pathology Prediction (Multipart File Upload)
- **Route**: `POST /plant-pathology/v1/predict`
- **Headers**: `Content-Type: multipart/form-data`
- **Form Data**: `file=@leaf.jpg`

---

## Render Deployment Guide

Deployment onto **Render** is straightforward with our included Blueprint configuration.

1. **Prerequisites**: Push your codebase to a GitHub or GitLab repository.
2. **Connect to Render**:
   - Go to [Render Dashboard](https://dashboard.render.com/) and click **New > Blueprint**.
   - Connect your repository.
3. **Load Blueprint Settings**:
   - Render reads `render.yaml` automatically and configures the environment variables, health checks, ports, and Dockerfile paths.
   - You only need to type in the sensitive variables (e.g. `API_KEY`, `GROQ_API_KEY`, `APPWRITE_API_KEY`, `APPWRITE_PROJECT_ID`, `APPWRITE_DATABASE_ID`).
4. **Deploy**: Click **Deploy** and Render will compile the container and boot it.

---

## Troubleshooting

- **Container size is too big**: Ensure `pyproject.toml` defines the index `https://download.pytorch.org/whl/cpu` for `torch` and `torchvision` under `[tool.uv.sources]` and `[[tool.uv.index]]` to fetch CPU-only packages, avoiding massive CUDA overheads.
- **Model weights not loading**: Verify that the file `mobilenetv2_plant.pth` is at `app/ml/model_assets/mobilenetv2_plant.pth`. This can be verified locally and during container build.
- **Appwrite database connectivity timeouts**: Check your network settings and verify that `APPWRITE_ENDPOINT` points to the correct regional server.

---

## Future Improvements

- **Database Fallbacks**: Implement a local SQLite layer as a database fallback if Appwrite returns network timeouts.
- **Async ML Inference**: Delegate PyTorch prediction calls to a background task queue (e.g. Celery) to support simultaneous file analysis tasks.
- **Extended Test Assertions**: Add integration mock tests covering full multi-stage crop lifecycle simulations.

---

## License

This project is licensed under the MIT License - see the LICENSE file for details.
