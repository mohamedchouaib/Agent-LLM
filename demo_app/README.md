# Notes Demo Application

A simple notes management application with Flask backend and Streamlit frontend.

## Quick Start

### 1. Start the Backend

```bash
cd demo_app/backend
pip install -r requirements.txt
python app.py
```

Backend runs at http://localhost:5000

### 2. Start the Frontend

```bash
cd demo_app/frontend
pip install streamlit httpx
streamlit run streamlit_frontend.py
```

Frontend runs at http://localhost:8501

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /notes | List all notes |
| POST | /notes | Create a note |
| GET | /notes/{id} | Get a note |
| PUT | /notes/{id} | Update a note |
| DELETE | /notes/{id} | Delete a note |
| GET | /health | Health check |

## Running Tests

```bash
cd demo_app/backend
pytest tests/ -v
```

## Environment Variables

- `API_URL`: Backend URL for frontend (default: http://localhost:5000)

## Project Structure

```
demo_app/
├── backend/
│   ├── app.py          # Flask application
│   ├── db.py           # SQLite database helper
│   ├── models.py       # Data models
│   ├── requirements.txt
│   └── tests/
│       └── test_api.py
├── frontend/
│   └── streamlit_frontend.py
└── README.md
```
