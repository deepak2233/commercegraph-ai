FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m -u 10001 appuser
COPY --chown=appuser:appuser . .
RUN mkdir -p /app/data/runtime && chown -R appuser:appuser /app/data
USER appuser
EXPOSE 8000
CMD ["uvicorn","commercegraph.api:app","--host","0.0.0.0","--port","8000"]
