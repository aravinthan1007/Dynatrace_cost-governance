FROM python:3.13-slim

WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
COPY clarity_app ./clarity_app
COPY static ./static
COPY .env.example ./.env.example

RUN pip install --no-cache-dir .

ENV PORT=8080

CMD ["uvicorn", "clarity_app.fast_api_app:app", "--host", "0.0.0.0", "--port", "8080"]
