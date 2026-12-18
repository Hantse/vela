FROM rust:1.86.0-slim-bookworm@sha256:57d415bbd61ce11e2d5f73de068103c7bd9f3188dc132c97cef4a8f62989e944 AS build
WORKDIR /src
COPY main.rs node.rs Cargo.toml Cargo.lock ./
RUN cargo build --locked --release --bins

FROM colmap/colmap:20261109.9263@sha256:4ffca49467bed9f1aef6944c5822d3da3b9257b3253fb4f0e22c012673185d98
COPY --from=build /src/target/release/vela-reconstruct /src/target/release/vela-node /usr/local/bin/
COPY metric.py requirements-metric.txt /usr/local/bin/
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-venv \
    && python3 -m venv /opt/metric \
    && /opt/metric/bin/pip install --no-cache-dir -r /usr/local/bin/requirements-metric.txt \
    && /opt/metric/bin/python /usr/local/bin/metric.py --help \
    && rm -rf /var/lib/apt/lists/*
ENV HOME=/tmp QT_QPA_PLATFORM=offscreen VELA_PYTHON=/opt/metric/bin/python
WORKDIR /tmp
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/vela-reconstruct"]
CMD ["--help"]
