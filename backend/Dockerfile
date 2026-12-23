FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7

# ORT_DISABLE_TELEMETRY: the text recognition runtime must not send usage data to its vendor
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ORT_DISABLE_TELEMETRY=1
WORKDIR /app

# Apply pending security updates of the base image.
# CI passes the current date, so the build cache never keeps outdated packages.
ARG OS_UPGRADE_DATE=unset
RUN echo "OS packages upgraded on $OS_UPGRADE_DATE" \
    && apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# Install the dependencies, then drop pip, setuptools and wheel: the runtime
# does not need them, and the copies bundled in the base image carry CVEs
COPY requirements.txt .
RUN pip install --no-cache-dir --require-hashes -r requirements.txt \
    && pip uninstall -y pip setuptools wheel \
    && rm -rf /usr/local/lib/python3.13/site-packages/pip* \
        /usr/local/lib/python3.13/site-packages/setuptools* \
        /usr/local/lib/python3.13/site-packages/pkg_resources \
        /usr/local/lib/python3.13/site-packages/wheel* \
        /usr/local/lib/python3.13/ensurepip \
        /usr/local/bin/pip /usr/local/bin/pip3*

COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app

RUN useradd --system --uid 1000 budgie
USER budgie

EXPOSE 8000
# Database migrations run on every start, then the API starts
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
