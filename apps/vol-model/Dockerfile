# Inferenz-Image fuer das Volatilitaetsmodell
FROM python:3.12-slim

WORKDIR /app

# PyTorch nur fuer CPU: deutlich kleineres Image als die CUDA-Variante
RUN pip install --no-cache-dir torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY train.py serve.py ./

# Das Modell wird beim Bauen trainiert (fester Seed, dadurch reproduzierbar).
# Spaeter ersetzt MLflow diesen Schritt: Dann wird das Modell aus der Registry geladen.
ARG MODEL_VERSION=0.1.0
RUN MODEL_VERSION=${MODEL_VERSION} python train.py

# Nicht als root laufen (Kubernetes-Best-Practice, auf OpenShift Pflicht)
RUN useradd --uid 10001 --no-create-home app && chown -R 10001:0 /app && chmod -R g=u /app
USER 10001

ENV TORCH_THREADS=1
EXPOSE 8000
CMD ["uvicorn", "serve:app", "--host", "0.0.0.0", "--port", "8000"]
