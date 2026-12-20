FROM python:3.12-slim
ENV CHROMIUM_PATH=/usr/bin/chromium HOME=/tmp
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=ca,mode=0444,target=/etc/ssl/certs/ca-certificates.crt \
    sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources && \
    apt-get update && apt-get install -y --no-install-recommends chromium && \
    pip install --no-cache-dir -r requirements.txt
COPY --chmod=644 app.py gemini_live.py audio.js ./
COPY --chmod=644 public/index.html ./public/index.html
USER 1000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0"]
