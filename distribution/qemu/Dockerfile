FROM debian:trixie-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends busybox-static cpio e2fsprogs \
        kmod linux-image-cloud-amd64 qemu-system-x86 xz-utils zstd \
    && chmod 0644 /boot/vmlinuz-* \
    && rm -rf /var/lib/apt/lists/*

COPY boot.sh /usr/local/bin/paos-qemu-boot
ENTRYPOINT ["bash", "/usr/local/bin/paos-qemu-boot"]
