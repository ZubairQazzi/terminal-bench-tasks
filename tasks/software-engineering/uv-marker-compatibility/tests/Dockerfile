FROM docker.io/library/rust@sha256:5d3170f8660a07782d5ff42abc55601d2df51d49e5397a8f22247341a658e128

RUN --mount=type=bind,source=native-debs,target=/opt/native-debs,readonly \
    cd /opt/native-debs && sha256sum --strict --check SHA256SUMS && cd / && \
    DEBIAN_FRONTEND=noninteractive apt-get -o Dir::Etc::sourcelist=/dev/null -o Dir::Etc::sourceparts=- -y --no-install-recommends install /opt/native-debs/*.deb
RUN --mount=type=bind,source=qa-components,target=/opt/rust-components,readonly \
    set -eu; cd /opt/rust-components; \
    printf '%s\n' '4c9389e4722b16499e5d47d89837ec84a4ef755f105ed2a84c038156064e01ab  rustfmt-preview.tar.xz' \
      '0d18df3bff6c852ef8243727fed075ecb33dbf93b8ab8c138c2f45e3f270102a  clippy-preview.tar.xz' | sha256sum -c -; \
    sysroot="$(rustc --print sysroot)"; \
    for name in rustfmt-preview clippy-preview; do \
      mkdir -p "/tmp/qa-$name"; \
      python3 -c 'import lzma, shutil, sys; stream = lzma.open(sys.argv[1]); shutil.copyfileobj(stream, sys.stdout.buffer)' "/opt/rust-components/$name.tar.xz" > "/tmp/qa-$name.tar"; \
      tar -xf "/tmp/qa-$name.tar" -C "/tmp/qa-$name" --strip-components=1; \
      rm "/tmp/qa-$name.tar"; \
      "/tmp/qa-$name/install.sh" --prefix="$sysroot" --disable-ldconfig; \
    done; \
    for name in rustfmt cargo-fmt clippy-driver cargo-clippy; do ln -s "$sysroot/bin/$name" "/usr/local/bin/$name"; done

RUN --mount=type=bind,source=crates.tar,target=/tmp/uv-crates.tar,readonly \
    --mount=type=bind,source=prepare-vendor.py,target=/tmp/prepare-vendor.py,readonly \
    echo 'f4f411fd95f0c0beaa0e67e287dc69f16d4b79394b6bd3a6b238c5f5b6c6f15a  /tmp/uv-crates.tar' | sha256sum -c - && \
    python3 /tmp/prepare-vendor.py /tmp/uv-crates.tar /opt/cargo-vendor
RUN useradd --create-home --shell /bin/bash maintainer && useradd --no-create-home --shell /usr/sbin/nologin uvcase && \
    mkdir -p /workspace /opt/uv-target /home/maintainer/.cargo /opt/uv-baseline/bin && \
    chown maintainer:maintainer /workspace /opt/uv-target /home/maintainer/.cargo /opt/uv-baseline/bin && \
    printf '%s\n' '[source.crates-io]' 'replace-with = "offline"' '[source.offline]' 'directory = "/opt/cargo-vendor"' '[net]' 'offline = true' >/home/maintainer/.cargo/config.toml
RUN --mount=type=bind,source=source.tar.gz,target=/opt/base.tar.gz,readonly \
    echo '20503f22cbe2b3bbd4ef084bfc04ed6909167c7f573d3384bb1aa68b49207732  /opt/base.tar.gz' | sha256sum -c - && \
    tar -xzf /opt/base.tar.gz --strip-components=1 --no-same-owner -C /workspace && chown -R maintainer:maintainer /workspace
COPY history.tar history.sha256 /opt/history/
COPY support/ /support/
ENV HOME=/home/maintainer CARGO_HOME=/home/maintainer/.cargo CARGO_TARGET_DIR=/opt/uv-target \
    CARGO_NET_OFFLINE=true CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_INCREMENTAL=0 \
    CARGO_BUILD_JOBS=3 AWS_LC_SYS_USE_SYSTEM=0 UV_OFFLINE=1 UV_PYTHON_DOWNLOADS=never
WORKDIR /workspace
USER maintainer
RUN cd /opt/history && sha256sum -c history.sha256 && mkdir -p /workspace/.git && tar -xf history.tar -C /workspace/.git && \
    git -C /workspace read-tree HEAD && test "$(git -C /workspace rev-parse HEAD)" = be71717c0ac14e7fcd18bff88d271dc677dc9a79 && \
    test "$(git -C /workspace rev-list --count HEAD)" = 12
RUN cargo build --locked --offline -p uv --bin uv && install -m 0755 /opt/uv-target/debug/uv /opt/uv-baseline/bin/uv
USER root
RUN chown -R root:root /opt/uv-baseline && chmod -R go-w /opt/uv-baseline
USER maintainer

# Harbor only injects the submission after starting this separate verifier.
USER root
WORKDIR /
RUN mv /workspace /opt/uv-image-checkout && install -d -m 0755 /workspace && install -d -m 0700 /opt/orion-grader /tests
RUN mkdir -p /run/orion-transfer && chmod 0700 /run/orion-transfer
COPY grader/ /opt/orion-grader/
COPY restore-workspace.py /usr/local/lib/orion-restore-workspace.py
COPY test.sh /tests/test.sh
RUN chmod 0700 /opt/orion-grader /tests && chmod 0755 /tests/test.sh
