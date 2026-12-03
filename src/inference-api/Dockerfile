FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y \
       --no-install-recommends \
       libgl1 \
       libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./requirements.txt

RUN python -m pip install --upgrade pip \
    && python -m pip install \
       --no-cache-dir \
       -r requirements.txt

COPY app ./app

# El modelo debe existir explícitamente en el contexto
# de build. No queremos una descarga silenciosa durante
# un experimento.
COPY yolo11n.pt ./yolo11n.pt

ENV YOLO_MODEL=/app/yolo11n.pt
ENV IMAGE_SIZE=640
ENV RETURN_ANNOTATED_IMAGE=false

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]