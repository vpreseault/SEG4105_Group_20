# 1. Base Image: Select an official lightweight runtime for your stack
FROM python:3.12-slim
# Tkinter needs the Tk shared libraries, which the slim image does not include
RUN apt-get update \
    && apt-get install -y --no-install-recommends tk \
    && rm -rf /var/lib/apt/lists/*
# 2. Working Directory: Set the internal container directory
WORKDIR /app
# 3. Dependencies: Copy dependency manifests first to leverage layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# 4. Application Code & Startup Command
COPY RIARS_app/ .
# RIARS is a Tkinter desktop app, so it opens a window on the host's X display instead of listening on a port
CMD ["python", "app.py"]
