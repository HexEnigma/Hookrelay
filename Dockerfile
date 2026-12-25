FROM node:lts-alpine AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
ENV VITE_MOCK_EVENTS=false
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DJANGO_SETTINGS_MODULE=config.settings.prod
WORKDIR /app
COPY backend/requirements/ requirements/
RUN pip install --no-cache-dir -r requirements/prod.txt
COPY backend/ .
COPY --from=frontend /build/dist /app/spa
# collectstatic only needs settings to load, not a real database
RUN DJANGO_SECRET_KEY=build-only DATABASE_URL=sqlite:////tmp/build.db python manage.py collectstatic --noinput
RUN useradd --create-home hookrelay && chown -R hookrelay /app
COPY start.sh /app/start.sh
RUN sed -i 's/\r$//' /app/start.sh && chmod +x /app/start.sh
USER hookrelay
EXPOSE 8000
CMD ["./start.sh"]
