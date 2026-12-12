FROM debian:trixie-slim

RUN case "$(dpkg --print-architecture)" in \
        amd64) set -- grub-pc-bin grub-efi-amd64-bin linux-image-cloud-amd64 ovmf qemu-system-x86 ;; \
        arm64) set -- grub-efi-arm64-bin linux-image-cloud-arm64 qemu-efi-aarch64 qemu-system-arm ;; \
        *) exit 1 ;; \
    esac \
    && apt-get update \
    && apt-get install -y --no-install-recommends busybox-static cpio e2fsprogs \
        grub2-common kmod mtools xorriso xz-utils zstd "$@" \
    && chmod 0644 /boot/vmlinuz-* \
    && rm -rf /var/lib/apt/lists/*

COPY boot.sh /usr/local/bin/paos-qemu-boot
COPY grub.cfg /usr/local/share/paos/grub.cfg
COPY grub-efi.cfg /usr/local/share/paos/grub-efi.cfg
COPY grub-slots.cfg /usr/local/share/paos/grub-slots.cfg
ENTRYPOINT ["bash", "/usr/local/bin/paos-qemu-boot"]
