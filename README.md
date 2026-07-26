# Vehicle CO2 Emissions — Regression Analysis + Mobile App

## Mission
Transportation drives a huge share of global greenhouse gas emissions. This
project supports a **climate/environment mission to curb transportation
emissions** by predicting a vehicle's CO2 output (g/km) directly from its
engine and fuel specs, so the impact of a vehicle choice/design can be
quantified before it's built or bought.

## Dataset
Government of Canada — Fuel Consumption Ratings (2014), mirrored on Kaggle as
["CO2 Emission by Vehicles"](https://www.kaggle.com/datasets/debajyotipodder/co2-emission-by-vehicles)
— 7,385 vehicles, 12 raw attributes (engine size, cylinders, fuel consumption,
fuel type, etc.).

## Video Demo
📺 **[Add your YouTube link here after recording — Task 4]**

## Live API
- Base URL:(https://linear-regression-model-7qi9.onrender.com/)
- Swagger UI docs: `https://linear-regression-model-7qi9.onrender.com/docs`

## Repository Structure
```
linear_regression_model/
├── summative/
│   ├── linear_regression/
│   │   ├── multivariate.ipynb        # EDA, feature engineering, 4 models, best-model export
│   │   └── CO2_Emissions_Canada.csv  # dataset
│   ├── API/
│   │   ├── prediction.py             # FastAPI app (predict + retrain endpoints)
│   │   ├── requirements.txt
│   │   ├── best_model.pkl            # saved best model (Random Forest)
│   │   ├── scaler.pkl                # saved StandardScaler
│   │   └── model_metadata.json       # feature order, fuel-type encoding, metrics
│   └── FlutterApp/
│       ├── lib/main.dart             # single-page prediction UI
│       └── pubspec.yaml
├── pyproject.toml
└── uv.lock
```

## Running the Notebook (Task 1)
```bash
uv sync
uv run jupyter notebook summative/linear_regression/multivariate.ipynb
```

## Running the API locally (Task 2)
```bash
cd summative/API
uv run uvicorn prediction:app --reload --port 8000
# open http://127.0.0.1:8000/docs
```
Deployed publicly on **Render** (Web Service, root dir `summative/API`,
build command `pip install -r requirements.txt`, start command
`uvicorn prediction:app --host 0.0.0.0 --port $PORT`).

## Running the Mobile App (Task 3)
1. Install the [Flutter SDK](https://docs.flutter.dev/get-started/install) and
   run `flutter doctor` to confirm your setup.
2. From `summative/FlutterApp/`, generate the platform folders (this repo only
   ships `lib/` and `pubspec.yaml`):
   ```bash
   flutter create .
   ```
3. Open `lib/main.dart` and set `baseUrl` to your deployed Render URL.
4. Get packages and run:
   ```bash
   flutter pub get
   flutter run
   ```
5. Enter Engine Size (L), Cylinders, Combined Fuel Consumption (L/100km), and
   Fuel Type (D/E/X/Z), then tap **Predict**.

## Retraining the model with new data
`POST <base-url>/retrain` with a CSV file (`multipart/form-data`, field name
`file`) containing the columns `Engine Size(L)`, `Cylinders`,
`Fuel Consumption Comb (L/100 km)`, `Fuel Type`, `CO2 Emissions(g/km)`. The
service appends the rows, retrains, and hot-swaps the model in place.
