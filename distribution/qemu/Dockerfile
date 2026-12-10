FROM debian:trixie-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends busybox-static cpio e2fsprogs \
        grub2-common grub-pc-bin grub-efi-amd64-bin kmod linux-image-cloud-amd64 \
        mtools ovmf qemu-system-x86 xorriso xz-utils zstd \
    && chmod 0644 /boot/vmlinuz-* \
    && rm -rf /var/lib/apt/lists/*

COPY boot.sh /usr/local/bin/paos-qemu-boot
COPY grub.cfg /usr/local/share/paos/grub.cfg
COPY grub-efi.cfg /usr/local/share/paos/grub-efi.cfg
ENTRYPOINT ["bash", "/usr/local/bin/paos-qemu-boot"]
