FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY water_twin/ ./water_twin/
COPY data/ ./data/
COPY main.py ./main.py

RUN addgroup --system --gid 10001 app \
    && adduser --system --uid 10001 --ingroup app app \
    && chown -R app:app /app

USER 10001:10001
ENTRYPOINT ["python", "main.py"]
CMD ["demo"]
