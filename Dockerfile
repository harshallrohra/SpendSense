# 1. Build the React page
FROM node:22-slim AS web
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

# 2. The API, which also serves the built page
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=web /app/spendsense/static ./spendsense/static
# Generate the dataset and train the categoriser at build time, so the image runs on its own.
RUN python data/generate.py && python -m spendsense.ml.train
EXPOSE 8000
CMD ["sh", "-c", "uvicorn spendsense.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
