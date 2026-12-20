FROM debian:trixie-20261123-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0

# Same signed Debian snapshot as the QEMU lab, with the general PC kernel.
RUN set -eux; \
    test "$(dpkg --print-architecture)" = amd64; \
    rm -f /etc/apt/sources.list.d/debian.sources; \
    printf '%s\n' \
        'deb [check-valid-until=no] http://snapshot.debian.org/archive/debian/20261123T000000Z/ trixie main' \
        'deb [check-valid-until=no] http://snapshot.debian.org/archive/debian/20261123T000000Z/ trixie-updates main' \
        'deb [check-valid-until=no] http://snapshot.debian.org/archive/debian-security/20261123T000000Z/ trixie-security main' \
        > /etc/apt/sources.list; \
    apt-get -o Acquire::Retries=3 -o APT::Update::Error-Mode=any update; \
    DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::Retries=3 install -y --no-install-recommends \
        linux-image-amd64 busybox-static cpio kmod grub-efi-amd64-bin grub2-common \
        mtools dosfstools gdisk util-linux xz-utils zstd gzip bzip2 lz4 zip unzip \
        qemu-system-x86 qemu-system-arm qemu-utils ovmf python3 libc6-dev gcc binutils file \
        clang lld openssl e2fsprogs \
        kbd fonts-wqy-microhei python3-pil; \
    apt-get check; \
    test -s /usr/share/fonts/truetype/wqy/wqy-microhei.ttc; \
    test -s /usr/lib/grub/x86_64-efi/normal.mod; \
    chmod 0644 /boot/vmlinuz-*; \
    install -d /usr/local/share/paos; \
    printf '%s\n' \
        'base_image=debian:trixie-20261123-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0' \
        'apt_snapshot=20261123T000000Z' \
        'apt_suites=trixie,trixie-updates,trixie-security' \
        > /usr/local/share/paos/container-build-lock.txt; \
    rm -rf /var/lib/apt/lists/*

ENV LC_ALL=C.UTF-8 TZ=UTC HOME=/tmp PYTHONDONTWRITEBYTECODE=1
WORKDIR /src
USER 65534:65534
