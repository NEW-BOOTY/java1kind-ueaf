# Copyright © 2025 Devin B. Royal. All Rights Reserved.
# OPTIONAL container image — Docker is never required to run UEAF (see INSTALLATION.md).
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends nodejs && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY . /app
ENV PYTHONPATH=/app/source
ENTRYPOINT ["python3", "-m", "ueaf"]
CMD ["demo", "/tmp/ueaf-demo-run"]
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
