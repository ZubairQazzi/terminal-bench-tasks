# Agent environment. Pin the base image by digest and every tool by version.
# Never COPY tests/ or solution/ here.
FROM ubuntu:24.04@sha256:<digest>

# Example: install pinned tools
# RUN apt-get update && apt-get install -y --no-install-recommends <pkg>=<version> && rm -rf /var/lib/apt/lists/*

# Example: fetch data at build time and verify it
# RUN curl -fsSL -o /data/input.tar.gz <stable-url> \
#  && echo "<sha256>  /data/input.tar.gz" | sha256sum -c -

WORKDIR /workspace
