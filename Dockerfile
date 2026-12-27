# Step 1: build the website with Node. The result is just HTML, CSS and JavaScript files.
FROM node:24-slim AS website
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Step 2: the Python server. It serves the API, /mcp and the website from one address.
FROM python:3.12-slim
WORKDIR /srv
COPY backend/requirements.txt backend/
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY data/ data/
COPY backend/ backend/
COPY --from=website /build/dist frontend/dist
WORKDIR /srv/backend
ENV PORT=8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port $PORT"]
