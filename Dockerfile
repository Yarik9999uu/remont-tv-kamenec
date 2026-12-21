FROM python:3.11-slim
WORKDIR /app
COPY relay_server.py .
CMD ["python", "relay_server.py"]
