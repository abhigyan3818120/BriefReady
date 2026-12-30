FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=5000
WORKDIR /app
RUN addgroup --system briefready && adduser --system --ingroup briefready briefready
COPY requirements.txt requirements-llm.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-llm.txt
COPY . .
RUN mkdir -p /app/instance && chown -R briefready:briefready /app
USER briefready
EXPOSE 5000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/api/health', timeout=3)" || exit 1
CMD ["gunicorn", "--workers", "2", "--threads", "4", "--timeout", "45", "--access-logfile", "-", "--error-logfile", "-", "wsgi:app"]
