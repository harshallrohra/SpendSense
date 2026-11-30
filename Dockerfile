FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Generate the dataset and train the categoriser at build time, so the image runs on its own.
RUN python data/generate.py && python -m spendsense.ml.train
EXPOSE 8000
CMD ["uvicorn", "spendsense.api:app", "--host", "0.0.0.0", "--port", "8000"]
