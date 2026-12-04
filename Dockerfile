FROM docker:29-cli AS docker-cli

FROM debian:trixie-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates python3 systemd \
    && rm -rf /var/lib/apt/lists/*
COPY --from=docker-cli /usr/local/bin/docker /usr/bin/docker
COPY monitor.py /app/monitor.py
ENTRYPOINT ["/usr/bin/python3", "/app/monitor.py"]
