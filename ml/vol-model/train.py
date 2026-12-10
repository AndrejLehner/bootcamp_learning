"""
Trainiert ein kleines PyTorch-Netz, das aus Optionsdaten die implizite
Volatilitaet schaetzt.

Idee: Wir erzeugen Trainingsdaten selbst mit der Black-Scholes-Formel.
Dabei kennen wir die "wahre" Volatilitaet, das Netz lernt, sie aus dem
Optionspreis zurueckzurechnen. Keine externen Daten, keine Lizenzfragen.

Ausgabe: model.pt (Gewichte) und model_meta.json (Version, Kennzahlen).
"""
import json
import math
import os

import numpy as np
import torch
from torch import nn

SEED = 42
N_SAMPLES = int(os.environ.get("N_SAMPLES", "200000"))
EPOCHS = int(os.environ.get("EPOCHS", "15"))
MODEL_VERSION = os.environ.get("MODEL_VERSION", "0.1.0")


def norm_cdf(x):
    return 0.5 * (1.0 + np.vectorize(math.erf)(x / math.sqrt(2.0)))


def bs_call(spot, strike, t, r, sigma):
    """Black-Scholes-Preis einer europaeischen Call-Option."""
    d1 = (np.log(spot / strike) + (r + 0.5 * sigma**2) * t) / (sigma * np.sqrt(t))
    d2 = d1 - sigma * np.sqrt(t)
    return spot * norm_cdf(d1) - strike * np.exp(-r * t) * norm_cdf(d2)


def make_features(spot, strike, t, r, price):
    """Normiert die Eingaben, damit das Netz unabhaengig vom Kursniveau lernt."""
    log_moneyness = np.log(strike / spot)
    intrinsic = np.maximum(spot - strike * np.exp(-r * t), 0.0)
    time_value = (price - intrinsic) / spot          # Zeitwert relativ zum Kurs
    return np.stack(
        [log_moneyness, np.sqrt(t), r, np.log(np.maximum(time_value, 1e-6))],
        axis=1,
    ).astype(np.float32)


def generate(n, rng):
    spot = np.full(n, 100.0)
    strike = spot * rng.uniform(0.7, 1.3, n)
    t = rng.uniform(0.05, 2.0, n)
    r = rng.uniform(0.0, 0.05, n)
    sigma = rng.uniform(0.05, 0.8, n)
    price = bs_call(spot, strike, t, r, sigma)
    intrinsic = np.maximum(spot - strike * np.exp(-r * t), 0.0)
    # Nur Faelle mit nennenswertem Zeitwert: sonst ist die Volatilitaet
    # aus dem Preis praktisch nicht bestimmbar.
    keep = (price - intrinsic) / spot > 1e-3
    x = make_features(spot[keep], strike[keep], t[keep], r[keep], price[keep])
    y = sigma[keep].astype(np.float32).reshape(-1, 1)
    return x, y


class VolNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(4, 64), nn.ReLU(),
            nn.Linear(64, 64), nn.ReLU(),
            nn.Linear(64, 1), nn.Softplus(),   # Volatilitaet ist immer > 0
        )

    def forward(self, x):
        return self.net(x)


def main():
    torch.manual_seed(SEED)
    rng = np.random.default_rng(SEED)
    x, y = generate(N_SAMPLES, rng)
    split = int(len(x) * 0.9)
    x_train, y_train = torch.from_numpy(x[:split]), torch.from_numpy(y[:split])
    x_test, y_test = torch.from_numpy(x[split:]), torch.from_numpy(y[split:])

    model = VolNet()
    opt = torch.optim.Adam(model.parameters(), lr=1e-3)
    loss_fn = nn.MSELoss()
    batch = 512

    for epoch in range(EPOCHS):
        perm = torch.randperm(len(x_train))
        for i in range(0, len(x_train), batch):
            idx = perm[i:i + batch]
            opt.zero_grad()
            loss = loss_fn(model(x_train[idx]), y_train[idx])
            loss.backward()
            opt.step()
        with torch.no_grad():
            mae = (model(x_test) - y_test).abs().mean().item()
        print(f"Epoche {epoch + 1}/{EPOCHS}: MAE Testdaten = {mae:.4f}")

    torch.save(model.state_dict(), "model.pt")
    meta = {
        "model_version": MODEL_VERSION,
        "test_mae_vol": round(mae, 5),
        "n_train": int(split),
        "features": ["log_moneyness", "sqrt_t", "rate", "log_time_value"],
    }
    with open("model_meta.json", "w") as f:
        json.dump(meta, f, indent=2)
    print("Gespeichert:", meta)


if __name__ == "__main__":
    main()
