"""
Inferenz-Dienst fuer das Volatilitaetsmodell.

Endpunkte:
  GET  /healthz  Liveness: Prozess lebt
  GET  /ready    Readiness: Modell ist geladen
  POST /predict  Schaetzt die implizite Volatilitaet einer Call-Option
  GET  /metrics  Prometheus-Metriken
"""
import json
import math
import os
import time

import numpy as np
import torch
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, Field

from train import VolNet, bs_call, make_features

# Threads passend zum CPU-Limit des Containers, sonst drosselt Kubernetes
torch.set_num_threads(int(os.environ.get("TORCH_THREADS", "1")))

PREDICTIONS = Counter("vol_predictions_total", "Anzahl Vorhersagen", ["status"])
LATENCY = Histogram("vol_prediction_seconds", "Dauer einer Vorhersage")
PREDICTED_VOL = Histogram(
    "vol_predicted_value", "Verteilung der geschaetzten Volatilitaet (Drift-Erkennung)",
    buckets=[0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0],
)
MODEL_INFO = Gauge("vol_model_info", "Geladene Modellversion", ["version"])

app = FastAPI(title="vol-model", version="0.1.0")
model = None
meta = {}


class OptionIn(BaseModel):
    spot: float = Field(gt=0, description="Kurs des Basiswerts")
    strike: float = Field(gt=0, description="Basispreis")
    maturity_years: float = Field(gt=0, le=5, description="Restlaufzeit in Jahren")
    rate: float = Field(ge=0, le=0.2, description="Zinssatz, z. B. 0.03")
    price: float = Field(gt=0, description="Preis der Call-Option je Basiswert")


@app.on_event("startup")
def load_model():
    global model, meta
    net = VolNet()
    net.load_state_dict(torch.load("model.pt", map_location="cpu"))
    net.eval()
    model = net
    with open("model_meta.json") as f:
        meta = json.load(f)
    MODEL_INFO.labels(version=meta["model_version"]).set(1)


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/ready")
def ready():
    if model is None:
        raise HTTPException(status_code=503, detail="Modell noch nicht geladen")
    return {"status": "ready", "model": meta}


@app.post("/predict")
def predict(o: OptionIn):
    start = time.perf_counter()
    intrinsic = max(o.spot - o.strike * math.exp(-o.rate * o.maturity_years), 0.0)
    if o.price <= intrinsic:
        PREDICTIONS.labels(status="rejected").inc()
        raise HTTPException(status_code=422, detail="Preis liegt nicht ueber dem inneren Wert")
    x = make_features(
        np.array([o.spot]), np.array([o.strike]), np.array([o.maturity_years]),
        np.array([o.rate]), np.array([o.price]),
    )
    with torch.no_grad():
        vol = float(model(torch.from_numpy(x)).item())
    check = float(bs_call(o.spot, o.strike, o.maturity_years, o.rate, vol))
    LATENCY.observe(time.perf_counter() - start)
    PREDICTED_VOL.observe(vol)
    PREDICTIONS.labels(status="ok").inc()
    return {
        "implied_vol": round(vol, 4),
        "bs_price_at_vol": round(check, 4),
        "model_version": meta["model_version"],
    }


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
