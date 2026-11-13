# ---------- Stage 1: build the React frontend ----------
FROM node:20-alpine AS frontend
WORKDIR /ui
COPY frontend_ui/package.json frontend_ui/package-lock.json ./
RUN npm ci
COPY frontend_ui/ ./
RUN npm run build

# ---------- Stage 2: Python backend + C++20 risk engine ----------
FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential g++ \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# CPU-only PyTorch first (much smaller than the CUDA build), then the other dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt

COPY python_backend ./python_backend
COPY cpp_core ./cpp_core

# Compile the native risk engine (produces cpp_core/cpp_risk*.so)
RUN cd cpp_core && python setup.py build_ext --inplace

# Compiled frontend, served by FastAPI
COPY --from=frontend /ui/dist ./frontend_ui/dist

# The SQLite database (positions, orders, decisions) lives here: mount a volume to keep it
RUN mkdir -p /app/data
VOLUME /app/data

EXPOSE 8000
CMD ["uvicorn", "python_backend.api:app", "--host", "0.0.0.0", "--port", "8000"]
