FROM python:3.12-alpine
RUN addgroup -g 1000 udfile && adduser -D -u 1000 -G udfile udfile
WORKDIR /app
COPY server.py .
RUN mkdir -p /data && chown -R udfile:udfile /data /app
USER udfile
ENV FILES_DIR=/data
EXPOSE 8000
CMD ["python", "server.py", "--host", "0.0.0.0", "--port", "8000"]
