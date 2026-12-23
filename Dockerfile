FROM python:3.14-slim-bookworm AS backend
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH="/srv/.venv/bin:$PATH"
RUN pip install --no-cache-dir uv==0.12.5 && useradd -u 10001 -m diary && mkdir /data .voices && chown diary /data .voices
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache
COPY app app
COPY kb kb
COPY alembic.ini ./
USER diary
ENV DATABASE_URL=sqlite:////data/foshol.db
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM backend AS hosted-api
ENV FOSHOL_HOSTED=1
CMD ["sh", "-ec", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-80} --no-access-log"]

FROM backend AS hosted-telegram
ENV FOSHOL_HOSTED=1
RUN python -m app.speech.install
CMD ["python", "-m", "app.hosted_worker"]

FROM node:25-bookworm-slim AS web-build
WORKDIR /srv
COPY web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY web/next.config.ts web/tsconfig.json ./
COPY web/src ./src
COPY web/public ./public
ARG NEXT_PUBLIC_TELEGRAM_BOT_USERNAME=FosholKhatabot
ENV NEXT_TELEMETRY_DISABLED=1 CONTAINER_BUILD=1
RUN npm run build

FROM node:25-bookworm-slim AS web
WORKDIR /srv
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3000
COPY --from=web-build --chown=node:node /srv/.next/standalone ./
COPY --from=web-build --chown=node:node /srv/.next/static ./.next/static
COPY --from=web-build --chown=node:node /srv/public ./public
USER node
CMD ["node","server.js"]
