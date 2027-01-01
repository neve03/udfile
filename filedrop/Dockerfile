FROM python:3.12-alpine
WORKDIR /app
COPY server.py .
ENV FILES_DIR=/uploads
EXPOSE 8000
CMD ["python", "server.py", "--host", "0.0.0.0", "--port", "8000"]
