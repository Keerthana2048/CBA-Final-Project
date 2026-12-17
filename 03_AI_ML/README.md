# SportSphere AI – AI/ML Module

## Student 3 – AI/ML Developer

This module provides Cricket and Football predictions using Machine Learning and FastAPI.

## Features

- Cricket Winner Prediction
- Football Winner Prediction
- Cricket Score Prediction
- Football Goals Prediction
- Match Analysis Report

## Project Files

- `ai_api.py` – FastAPI application
- `cricket_model.py` – Cricket winner model training
- `football_model.py` – Football winner model training
- `score_model.py` – Score prediction models
- `match_analyst.py` – Match analysis report
- `requirements.txt` – Required Python libraries

## Requirements

- Python 3.11 or later
- Git
- Git LFS

## How to Run the Project on Localhost

### Step 1: Clone the repository

```bash
git clone https://github.com/Keerthana2048/CBA-Final-Project.git
cd CBA-Final-Project
```

### Step 2: Download ML model files

```bash
git lfs install
git lfs pull
```

### Step 3: Install required libraries

```bash
python -m pip install -r 03_AI_ML/requirements.txt
```

### Step 4: Start the FastAPI server

```bash
python -m uvicorn ai_api:app --app-dir 03_AI_ML --port 8002
```

### Step 5: Open API documentation

Open your browser and visit:

http://127.0.0.1:8002/docs

You can test all prediction APIs using Swagger UI.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Home |
| GET | `/health` | Health check |
| POST | `/predict/cricket-winner` | Cricket winner prediction |
| POST | `/predict/football-winner` | Football winner prediction |
| POST | `/predict/cricket-score` | Cricket score prediction |
| POST | `/predict/football-goals` | Football goals prediction |
| POST | `/match-analysis` | Match analysis report |

## Important Note

The machine learning models are experimental. Predictions are estimates and are not guaranteed to be accurate.

The Match Analyst currently generates a template-based report.

## Developed By

Student 3 – AI/ML Developer  
SportSphere AI Project
