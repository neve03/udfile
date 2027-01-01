FROM python:3.12-alpine
RUN apk add --no-cache su-exec
WORKDIR /app
COPY server.py index.html app.js style.css ./
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh
ENV FILES_DIR=/data
EXPOSE 8000
ENTRYPOINT ["docker-entrypoint.sh"]
