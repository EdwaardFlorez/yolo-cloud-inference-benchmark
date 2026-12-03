FROM nvcr.io/nvidia/tritonserver:26.02-py3

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y \
       --no-install-recommends \
       libgl1 \
    && pip install \
       --no-cache-dir \
       opencv-python-headless \
       numpy \
    && rm -rf /var/lib/apt/lists/*

COPY model_repository \
     /models/model_repository

EXPOSE 8000
EXPOSE 8001
EXPOSE 8002

CMD ["tritonserver", "--model-repository=/models/model_repository", "--disable-auto-complete-config", "--strict-readiness=true", "--exit-on-error=true"]