FROM debian:trixie-20261123-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0

RUN set -eux; \
    rm -f /etc/apt/sources.list.d/debian.sources; \
    printf '%s\n' \
        'deb [check-valid-until=no] https://snapshot.debian.org/archive/debian/20261123T000000Z/ trixie main' \
        'deb [check-valid-until=no] https://snapshot.debian.org/archive/debian/20261123T000000Z/ trixie-updates main' \
        'deb [check-valid-until=no] https://snapshot.debian.org/archive/debian-security/20261123T000000Z/ trixie-security main' \
        > /etc/apt/sources.list; \
    case "$(dpkg --print-architecture)" in \
        amd64) set -- grub-pc-bin grub-efi-amd64-bin linux-image-cloud-amd64 ovmf qemu-system-x86 ;; \
        arm64) set -- grub-efi-arm64-bin linux-image-cloud-arm64 qemu-efi-aarch64 qemu-system-arm ;; \
        *) exit 1 ;; \
    esac; \
    apt-get update; \
    apt-get install -y --no-install-recommends busybox-static cpio e2fsprogs \
        grub2-common kmod mtools xorriso xz-utils zstd "$@"; \
    install -d /usr/local/share/paos; \
    printf '%s\n' \
        'base_image=debian:trixie-20261123-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0' \
        'apt_snapshot=20261123T000000Z' \
        'apt_suites=trixie,trixie-updates,trixie-security' \
        > /usr/local/share/paos/container-build-lock.txt; \
    chmod 0644 /boot/vmlinuz-*; \
    rm -rf /var/lib/apt/lists/*

COPY boot.sh /usr/local/bin/paos-qemu-boot
COPY grub.cfg /usr/local/share/paos/grub.cfg
COPY grub-efi.cfg /usr/local/share/paos/grub-efi.cfg
COPY grub-slots.cfg /usr/local/share/paos/grub-slots.cfg
ENTRYPOINT ["bash", "/usr/local/bin/paos-qemu-boot"]
