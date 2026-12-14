FROM python:3.12-alpine
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && adduser -D -u 10001 app \
    && mkdir -p /data /config \
    && chown app:app /data
COPY purpose_board ./purpose_board
COPY config.example.yaml ./config.example.yaml
USER app
ENV PURPOSE_BOARD_DB=/data/purpose-board.db
ENV PURPOSE_BOARD_CONFIG=/config/config.yaml
EXPOSE 8080
CMD ["python", "-m", "purpose_board"]
