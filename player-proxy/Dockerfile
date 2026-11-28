FROM python:3.12-alpine
RUN apk add --no-cache ffmpeg
WORKDIR /app
COPY server.py fallback.js /app/
EXPOSE 8090
ENTRYPOINT ["python3", "/app/server.py"]
