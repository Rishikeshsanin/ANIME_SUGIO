FROM python:3.12-slim AS build
WORKDIR /app
COPY requirements-runtime.lock.txt .
RUN python -m pip install --no-cache-dir --prefix=/install -r requirements-runtime.lock.txt
COPY tools/import_open_catalog.py tools/import_open_catalog.py
RUN python tools/import_open_catalog.py

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 SUGIO_ENV=production SUGIO_CATALOG=/app/data/catalog-current.csv OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
WORKDIR /app
COPY --from=build /install /usr/local
COPY --from=build /app/data/catalog-current.csv /app/data/catalog-current.manifest.json /app/data/
COPY data/ATTRIBUTION.md data/OPEN_DATABASE_LICENSE.txt /app/data/
COPY sugio /app/sugio
COPY web /app/web
RUN python -m pip check && useradd --system --uid 10001 --no-create-home sugio
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=45s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:'+__import__('os').environ.get('PORT','8000')+'/api/health',timeout=4).read()"
CMD ["sh","-c","exec python -m uvicorn sugio.api:app --host 0.0.0.0 --port \"${PORT:-8000}\" --workers 1 --limit-concurrency 24 --timeout-keep-alive 5 --no-proxy-headers"]
