"""
Vehicle CO2 Emissions Prediction API
-------------------------------------
FastAPI service that wraps the best-performing regression model saved by
summative/linear_regression/multivariate.ipynb (Random Forest, trained on the
Canada Government "Fuel Consumption Ratings" dataset).

Run locally:
    uv run uvicorn prediction:app --reload --port 8000
    # then open http://127.0.0.1:8000/docs

Endpoints:
    GET  /            -> health/info
    POST /predict      -> single CO2 emissions prediction
    POST /retrain       -> upload a CSV of new labelled data to retrain the model in place
"""

import json
import os
from enum import Enum

import joblib
import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

# --------------------------------------------------------------------------
# Paths / artifacts
# --------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "best_model.pkl")
SCALER_PATH = os.path.join(BASE_DIR, "scaler.pkl")
META_PATH = os.path.join(BASE_DIR, "model_metadata.json")
TRAINING_DATA_PATH = os.path.join(BASE_DIR, "training_data_running.csv")

app = FastAPI(
    title="Vehicle CO2 Emissions Prediction API",
    description=(
        "Predicts a vehicle's CO2 emissions (g/km) from its engine size, cylinder "
        "count, combined fuel consumption, and fuel type. Built to support a "
        "climate/environment mission: quantifying transportation emissions before "
        "a vehicle is bought or built."
    ),
    version="1.0.0",
)

# --------------------------------------------------------------------------
# CORS
# --------------------------------------------------------------------------
# CORS is a *browser*-enforced restriction: the Flutter mobile app's HTTP client
# (http/dio package) does not send an Origin header and is NEVER blocked by this
# middleware regardless of configuration. This block exists to control which
# *websites* (browser JS contexts) may call the API -- e.g. the Swagger UI page
# itself, or a local dev server -- rather than opening the API to every website
# on the internet with a wildcard allow_origins=["*"].
ALLOWED_ORIGINS = [
    "http://localhost",
    "http://localhost:3000",
    "http://localhost:8080",
    "http://127.0.0.1",
    "http://127.0.0.1:5500",
    # Once deployed, add your own Render URL here, e.g.:
    # "https://co2-emissions-api-xxxx.onrender.com",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)

# --------------------------------------------------------------------------
# Load model artifacts at startup
# --------------------------------------------------------------------------
model = joblib.load(MODEL_PATH)
scaler = joblib.load(SCALER_PATH)
with open(META_PATH) as f:
    metadata = json.load(f)

FEATURES = metadata["features_in_order"]          # ["Engine Size(L)", "Cylinders", "Fuel Consumption Comb (L/100 km)", "Fuel_Type_Enc"]
FUEL_MAP = metadata["fuel_type_encoding"]           # {"D": 0, "E": 1, "X": 2, "Z": 3}


# --------------------------------------------------------------------------
# Pydantic schemas — enforce datatype + realistic range per variable
# --------------------------------------------------------------------------
class FuelType(str, Enum):
    diesel = "D"
    ethanol_e85 = "E"
    regular_gasoline = "X"
    premium_gasoline = "Z"


class PredictionInput(BaseModel):
    engine_size: float = Field(
        ..., ge=0.8, le=9.0, description="Engine displacement in litres (L). Training range: 0.9-8.4."
    )
    cylinders: int = Field(
        ..., ge=2, le=16, description="Number of engine cylinders. Training range: 3-16."
    )
    fuel_consumption_comb: float = Field(
        ..., ge=3.0, le=28.0, description="Combined city/highway fuel consumption, L/100km. Training range: 4.1-26.1."
    )
    fuel_type: FuelType = Field(
        ..., description="D=Diesel, E=Ethanol (E85), X=Regular gasoline, Z=Premium gasoline"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "engine_size": 3.5,
                "cylinders": 6,
                "fuel_consumption_comb": 10.5,
                "fuel_type": "Z",
            }
        }
    )


class PredictionOutput(BaseModel):
    predicted_co2_emissions_g_per_km: float
    model_used: str


# --------------------------------------------------------------------------
# Routes
# --------------------------------------------------------------------------
@app.get("/")
def root():
    return {
        "message": "Vehicle CO2 Emissions Prediction API is running.",
        "docs": "/docs",
        "predict_endpoint": "POST /predict",
        "retrain_endpoint": "POST /retrain",
        "current_model": metadata.get("best_model_name"),
        "current_test_r2": metadata.get("test_r2"),
    }


@app.post("/predict", response_model=PredictionOutput)
def predict(payload: PredictionInput):
    """Predict CO2 emissions (g/km) for a single vehicle."""
    try:
        encoded_fuel = FUEL_MAP[payload.fuel_type.value]
        row = pd.DataFrame(
            [[payload.engine_size, payload.cylinders, payload.fuel_consumption_comb, encoded_fuel]],
            columns=FEATURES,
        )
        row_scaled = scaler.transform(row)
        prediction = float(model.predict(row_scaled)[0])
        return PredictionOutput(
            predicted_co2_emissions_g_per_km=round(prediction, 2),
            model_used=metadata["best_model_name"],
        )
    except Exception as e:  # pragma: no cover
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/retrain")
async def retrain(file: UploadFile = File(...)):
    """
    Upload a CSV of new labelled vehicle data to trigger a live retrain.

    Required columns (same raw names as the original training CSV):
      'Engine Size(L)', 'Cylinders', 'Fuel Consumption Comb (L/100 km)',
      'Fuel Type' (one of D/E/X/Z), 'CO2 Emissions(g/km)'

    The new rows are appended to a running training set on disk, the model is
    refit end-to-end with the same feature engineering used in the notebook,
    and best_model.pkl / scaler.pkl / model_metadata.json are overwritten in
    place -- the very next call to /predict immediately uses the updated model.
    """
    global model, scaler, metadata

    try:
        new_df = pd.read_csv(file.file)
        required_cols = {
            "Engine Size(L)", "Cylinders", "Fuel Consumption Comb (L/100 km)",
            "Fuel Type", "CO2 Emissions(g/km)",
        }
        if not required_cols.issubset(new_df.columns):
            raise HTTPException(
                status_code=422,
                detail=f"CSV must contain columns: {sorted(required_cols)}",
            )

        # Persist a cumulative running training set so retraining compounds over time
        if os.path.exists(TRAINING_DATA_PATH):
            full_df = pd.concat([pd.read_csv(TRAINING_DATA_PATH), new_df], ignore_index=True)
        else:
            full_df = new_df.copy()
        full_df.to_csv(TRAINING_DATA_PATH, index=False)

        # Same feature engineering as the training notebook
        full_df = full_df[full_df["Fuel Type"].isin(FUEL_MAP.keys())].copy()
        full_df["Fuel_Type_Enc"] = full_df["Fuel Type"].map(FUEL_MAP)
        X = full_df[FEATURES]
        y = full_df["CO2 Emissions(g/km)"]

        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        new_scaler = StandardScaler()
        X_train_scaled = new_scaler.fit_transform(X_train)
        X_test_scaled = new_scaler.transform(X_test)

        new_model = RandomForestRegressor(n_estimators=200, max_depth=10, random_state=42, n_jobs=-1)
        new_model.fit(X_train_scaled, y_train)
        preds = new_model.predict(X_test_scaled)
        new_mse = mean_squared_error(y_test, preds)
        new_r2 = r2_score(y_test, preds)

        joblib.dump(new_model, MODEL_PATH)
        joblib.dump(new_scaler, SCALER_PATH)
        metadata["test_mse"] = float(new_mse)
        metadata["test_rmse"] = float(new_mse ** 0.5)
        metadata["test_r2"] = float(new_r2)
        metadata["training_rows"] = int(len(full_df))
        with open(META_PATH, "w") as f:
            json.dump(metadata, f, indent=2)

        # Hot-swap the in-memory model/scaler so /predict uses the new model immediately
        model, scaler = new_model, new_scaler

        return {
            "message": "Model retrained successfully.",
            "new_training_rows": int(len(full_df)),
            "test_mse": round(new_mse, 3),
            "test_r2": round(new_r2, 4),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
