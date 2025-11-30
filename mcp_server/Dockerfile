FROM python:3.10-slim

WORKDIR /app

# Install build tools
RUN pip install --no-cache-dir --upgrade pip build

# Copy project definition
COPY pyproject.toml .

# Install dependencies and the project
# We copy src first so pip install . works (it needs to find the package)
COPY src src
RUN pip install --no-cache-dir .

# Set environment variables
ENV PYTHONUNBUFFERED=1

# Entrypoint
ENTRYPOINT ["python", "-m", "mcp_server.app"]
