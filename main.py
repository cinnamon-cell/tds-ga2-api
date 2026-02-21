from fastapi import FastAPI, UploadFile, File, Header, HTTPException, Request, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional
import pandas as pd
import json
import math
import io
import os

app = FastAPI()

# Enable CORS for all routes
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Configuration & Data ---
EMAIL = "23f3003410@ds.study.iitm.ac.in"

# Q18 Config
Q18_AUTH_HEADER = "X-Upload-Token-9120"
Q18_AUTH_VALUE = "dplbopll5my46z92"
Q18_MAX_SIZE_KB = 87
Q18_ALLOWED_EXTS = {".csv", ".json", ".txt"}

# Load Data (Relative to main.py)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STUDENTS_CSV = os.path.join(BASE_DIR, "q-fastapi.csv")
LATENCY_JSON = os.path.join(BASE_DIR, "q-vercel-latency.json")

# Helpers
def calculate_p95(values: List[float]) -> float:
    if not values: return 0.0
    sorted_vals = sorted(values)
    idx = (len(sorted_vals) - 1) * 0.95
    lower = math.floor(idx)
    upper = lower + 1
    frac = idx - lower
    if upper < len(sorted_vals):
        return sorted_vals[lower] + frac * (sorted_vals[upper] - sorted_vals[lower])
    return sorted_vals[lower]

# --- Endpoints ---

@app.get("/")
async def root():
    return {"message": "TDS GA2 All-in-One API", "email": EMAIL}

# Q13: Student Data
@app.get("/api/students")
async def get_students(class_name: Optional[List[str]] = Query(None, alias="class")):
    df = pd.read_csv(STUDENTS_CSV)
    if class_name:
        df = df[df["class"].isin(class_name)]
    return {"students": df.to_dict(orient="records")}

# Q14: Vercel Latency Analytics
@app.post("/api/latency")
async def latency_analytics(request: Request):
    with open(LATENCY_JSON, "r") as f:
        telemetry_data = json.load(f)
    
    body = await request.json()
    regions = body.get("regions", [])
    threshold_ms = body.get("threshold_ms", 0)
    
    results = []
    for region in regions:
        region_rows = [r for r in telemetry_data if r["region"] == region]
        if not region_rows: continue
        latencies = [r["latency_ms"] for r in region_rows]
        uptimes = [r["uptime_pct"] for r in region_rows]
        results.append({
            "region": region,
            "avg_latency": round(sum(latencies) / len(latencies), 2),
            "p95_latency": round(calculate_p95(latencies), 2),
            "avg_uptime": round(sum(uptimes) / len(uptimes), 3),
            "breaches": len([l for l in latencies if l > threshold_ms])
        })
    return {"regions": results}

# Q18: File Validation
@app.post("/api/upload")
async def upload_file(request: Request, file: UploadFile = File(...)):
    if request.headers.get(Q18_AUTH_HEADER) != Q18_AUTH_VALUE:
        raise HTTPException(status_code=401)
    if not any(file.filename.endswith(ext) for ext in Q18_ALLOWED_EXTS):
        raise HTTPException(status_code=400)
    
    content = await file.read()
    if len(content) > Q18_MAX_SIZE_KB * 1024:
        raise HTTPException(status_code=413)
        
    if file.filename.endswith(".csv"):
        df = pd.read_csv(io.BytesIO(content))
        return {
            "email": EMAIL,
            "filename": file.filename,
            "rows": len(df),
            "columns": list(df.columns),
            "totalValue": round(float(df["value"].sum()), 2),
            "categoryCounts": df["category"].value_counts().to_dict()
        }
    return {"email": EMAIL, "filename": file.filename, "status": "received"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
