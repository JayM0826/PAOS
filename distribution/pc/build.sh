#!/usr/bin/env bash
# Offline virtual USB assembly / 离线组装虚拟 U 盘
set -euo pipefail
umask 022
export LC_ALL=C TZ=UTC

fail() { printf 'PC image: %s\n' "$*" >&2; exit 1; }

# Preserve kmod order across requests. Never interpret install commands.
# 保留依赖顺序，拒绝执行安装命令。
driver_plan() {
    local action path rest mode=${1:-}
    local -A seen=()
    while read -r action path rest; do
        [[ -z $rest ]] || return 1
        case $action in
            builtin) [[ $path =~ ^[a-zA-Z0-9_-]+$ ]] || return 1 ;;
            insmod)
                [[ $path =~ ^(/usr)?/lib/modules/([^/]+)/kernel/([a-zA-Z0-9_+./-]+\.ko(\.(xz|gz|zst))?)$ &&
                   ${BASH_REMATCH[2]} == "$release" && $path != *..* ]] || return 1
                # Debian adds an optional SSE4.2 accelerator for ext4. The
                # baseline QEMU CPU uses the mandatory generic driver instead.
                # 仿真 CPU 不保证支持 SSE4.2，助理镜像固定使用通用 CRC32C。
                if [[ ( $mode == --assistant || $mode == --resident || $mode == --unified || $mode == --unified-edge ) && $path == */crc32c-intel.ko* ]]; then
                    continue
                fi
                ;;
            *) return 1 ;;
        esac
        [[ ! ${seen[$path]+yes} ]] || continue
        seen[$path]=1
        printf '%s %s\n' "$action" "$path"
    done
    (( ${#seen[@]} > 0 ))
}

self_test() {
    local release=fixture result bad
    local base=/lib/modules/fixture/kernel
    local lines="builtin usbcore
insmod $base/a.ko.xz
insmod /usr$base/b.ko.zst
insmod $base/c.ko.gz
insmod $base/d.ko"
    result=$(driver_plan <<< "$lines"$'\n'"$lines")
    [[ $result == "$lines" ]] || fail 'driver order'
    local intel="insmod $base/arch/x86/crypto/crc32c-intel.ko.xz"
    local generic="insmod $base/crypto/crc32c_generic.ko.xz"
    result=$(driver_plan --assistant <<< "$intel"$'\n'"$generic")
    [[ $result == "$generic" ]] || fail 'assistant generic CRC32C'
    result=$(driver_plan --resident <<< "$intel"$'\n'"$generic")
    [[ $result == "$generic" ]] || fail 'resident generic CRC32C'
    result=$(driver_plan --fabric <<< "$intel"$'\n'"$generic")
    [[ $result == "$intel"$'\n'"$generic" ]] || fail 'unexpected driver removal'
    for bad in '' 'install false' 'insmod /lib/modules/other/kernel/a.ko' \
        "insmod $base/../a.ko" "insmod $base/a.ko.bad" "insmod $base/a.ko arg"; do
        if driver_plan <<< "$bad" >/dev/null; then fail 'unsafe driver plan'; fi
    done
    printf 'driver plan tests passed\n'
}

if [[ $# == 1 && $1 == --self-test ]]; then
    self_test
    exit
fi

preview=
if [[ $# == 6 && $3 == --developer ]]; then
    monitor=$5
    process=$6
    for pkg in "$monitor" "$process"; do
        [[ $pkg == /* && -f $pkg && ! -L $pkg ]] || fail 'need reviewed applications'
    done
    preview=$4
    [[ $preview == /* && -x $preview && -f $preview && ! -L $preview ]] || fail 'need reviewed app runner'
    set -- "$1" "$2" --unified
fi
[[ ( $# == 2 || ( $# == 3 && ( $3 == --probe-crash || $3 == --fabric || $3 == --assistant || $3 == --resident || $3 == --standalone || $3 == --unified || $3 == --unified-edge ) ) ) &&
   $EUID != 0 && $(uname -sm) == 'Linux x86_64' ]] ||
    fail 'expected nonroot Linux build with optional --probe-crash, --fabric, --assistant, --resident, --standalone, --unified or --unified-edge'
unified=no
if [[ ${3:-} == --unified || ${3:-} == --unified-edge ]]; then unified=yes; fi
out=$1
cli=$2
[[ $out == /* && -d $out && ! -L $out && -z $(find "$out" -mindepth 1 -print -quit) ]] || fail 'need empty output directory'
[[ $cli == /* && -f $cli && -x $cli && ! -L $cli ]] || fail 'missing packaged CLI'
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-1704067200}
[[ $SOURCE_DATE_EPOCH =~ ^[1-9][0-9]{8,9}$ && $SOURCE_DATE_EPOCH -le 4294967295 ]] || fail 'invalid epoch'
pc=distribution/pc
kernels=(/boot/vmlinuz-*-amd64)
[[ ${#kernels[@]} == 1 && -r ${kernels[0]} ]] || fail 'expected one generic kernel'
kernel=${kernels[0]}
release=${kernel#/boot/vmlinuz-}
config=/boot/config-$release
work=$(mktemp -d /tmp/paos-image.XXXXXXXX)
trap 'rm -rf -- "$work"' EXIT
root=$work/root
esp=$out/esp
efi=$esp/EFI/BOOT
mkdir -p "$root"/{bin,dev,proc,sys,state,drivers} "$efi" "$esp/boot"
install -m 0644 "$kernel" "$esp/boot/vmlinuz"
install -m 0700 /bin/busybox "$root/busybox"
install -m 0755 "$cli" "$root/bin/paos"

# Keep the loader's absolute guest paths. / 保留动态加载器在访客中的路径。
ldd "$cli" > "$work/ldd"
grep -q 'not found' "$work/ldd" && fail 'unresolved CLI dependency'
awk '$2 == "=>" {print $3} $1 ~ /^\// {print $1}' "$work/ldd" > "$work/libs"
[[ -s $work/libs ]] || fail 'missing runtime loader'
while read -r lib; do
    [[ $lib =~ ^(/usr)?/lib(64)?/[a-zA-Z0-9_+./-]+$ && $lib != *..* ]] || fail 'unexpected library'
    install -D -m 0755 "$lib" "$root$lib"
done < "$work/libs"

if [[ $unified == yes ]]; then
    target=distribution/unified
    role=desktop
    if [[ $3 == --unified-edge ]]; then role=edge; fi
    mkdir "$root/persist"
    printf '%s\n' "$role" > "$root/role"
    install -m 0755 "$target/init.sh" "$root/init"
    /usr/bin/python3 -IB - "$root" "$role" <<'PY'
from pathlib import Path
import sys

sys.path.insert(0, str(Path("distribution/fabric").resolve()))
import image_pack

root = Path(sys.argv[1])
# Only live guest modules, no provisioning tools or enrolled credentials.
# 仅打包来宾所需模块，不装入预置工具或登记凭据。
packages = {
    "fabric": ("jobs", "trust", "service", "discovery"),
    "assistant": ("__init__", "core"),
    "inference": ("__init__", "budget"),
    "resident": ("__init__", "core", "identity", "network"),
    "unified": ("__init__", "guest", "network", "indicator", "services", "link_state", "anchor"),
}
if sys.argv[2] == "desktop":
    packages["fabric"] += ("panel",)
    packages["assistant"] += ("intelligence", "keyboard", "panel")
    packages["inference"] = image_pack.ASSISTANT["inference"] + ("guest_status", "tunnel_trial")
    packages["resident"] += ("assistant", "panel", "guest", "indicator")
    packages["unified"] += ("reports", "panel", "history", "desk", "notes", "desk_keys",
                            "raster", "workspace", "insights", "devices", "notestore", "filestore", "documents", "catalog", "text_service", "app_process", "alpha_guest",
                            "app_manifest", "app_registry", "app_broker", "app_runtime", "core_guest",
                            "checkpoint", "journal", "transaction", "recovery_guest", "meter_store", "meter_guest",
                            "shared_codec", "shared_store", "doc_task", "resident_task", "resident_query",
                            "async_task", "query_process", "credential",
                            "event_task", "event_process", "service_launch", "native_transport",
                            "home_text", "task_store", "task_queue",
                            "agent_core", "agent_channel", "agent_service", "agent_store", "agent_cli", "agent_desktop",
                            "domain_service", "domain_identity", "domain_peer", "domain_jobs", "domain_migrate",
                            "package_service", "package_store", "wasm_app",
                            "event_memory", "resource_status", "plan_service", "resource_registry", "goal_service", "goal_policy", "goal_planner")
    packages["standalone"] = ("__init__", "guest", "panel", "disk")
image_pack.ASSISTANT.clear()
image_pack.ASSISTANT.update(packages)
image_pack.EXTENSIONS += ("_multiprocessing", "_posixshmem")
image_pack.package(root, assistant=True)
PY
    gcc -std=gnu11 -static -O2 -Wall -Wextra -Werror distribution/fabric/route.c -o "$root/bin/fabric-route"
    inputs=("$pc"/{build.sh,disk.py,Dockerfile,live.h,query.c} "$target"/{init.sh,image.sh}
            distribution/fabric/{image_pack.py,route.c} distribution/constellation/{meminfo.h,node.h})
    if [[ $role == desktop ]]; then
        install -m 0755 distribution/standalone/init.sh "$root/standalone-init"
        for package in standalone resident unified; do
            /usr/bin/python3 -B -m "distribution.$package.panel" "$root/distribution/$package"
        done
        inputs+=(distribution/standalone/init.sh distribution/fabric/panel_assets.py
                 distribution/assistant/assets.py /usr/share/fonts/truetype/wqy/wqy-microhei.ttc)
    fi
    if [[ -n $preview ]]; then
        install -m755 "$preview" "$root/bin/paos-runner"
        install -m644 distribution/preview/init.sh "$root/preview.sh"
        mkdir "$root/distribution/preview"
        mkdir -p "$root/opt/preview"
        install -m644 "$monitor" "$root/opt/preview/monitor.paos"
        install -m644 "$process" "$root/opt/preview/process.paos"
        for module in service packages broker documents system_views native screen; do
            install -m644 "distribution/preview/$module.py" "$root/distribution/preview/"
        done
        mkdir -p "$root/sdk/preview"
        install -m644 sdk/preview/planner.py "$root/sdk/preview/planner.py"
        install -m644 sdk/preview/pinyin.py "$root/sdk/preview/pinyin.py"
        /usr/bin/python3 -B -m distribution.preview.glyphs "$root/distribution/preview"
        inputs+=(distribution/preview/init.sh sdk/preview/planner.py sdk/preview/pinyin.py
                 distribution/preview/glyphs.py)
    fi
    sources=()
    for module in "$root"/distribution/*/*.py; do sources+=("${module#"$root/"}"); done
elif [[ ${3:-} == --standalone ]]; then
    # The portable desktop has no enrollment, discovery or model client.
    # 独立桌面不打包登记材料、发现服务或模型客户端。
    target=distribution/standalone
    install -m 0755 "$target/init.sh" "$root/init"
    /usr/bin/python3 -IB - "$root" <<'PY'
from pathlib import Path
import sys

sys.path.insert(0, str(Path("distribution/fabric").resolve()))
import image_pack

root = Path(sys.argv[1])
image_pack.ASSISTANT = {
    "standalone": ("__init__", "guest", "panel"),
    "assistant": ("__init__", "core", "keyboard", "panel"),
    "fabric": ("jobs", "panel"),
    "inference": ("__init__", "budget"),
}
image_pack.package(root, assistant=True)
# Keep the SQLite extension but omit both lab-only command line tools.
# 保留 SQLite 扩展，移除两个仅供实验环境使用的工具。
for tool in ("usr/sbin/blkid", "usr/bin/openssl"):
    (root / tool).unlink()
PY
    /usr/bin/python3 -B -m distribution.standalone.panel "$root/$target"
    inputs=("$pc"/{build.sh,disk.py,Dockerfile} "$target"/{init.sh,image.sh}
            distribution/fabric/{image_pack.py,panel_assets.py} distribution/assistant/assets.py
            /usr/share/fonts/truetype/wqy/wqy-microhei.ttc)
    sources=()
    for module in "$root"/distribution/*/*.py; do sources+=("${module#"$root/"}"); done
elif [[ ${3:-} == --fabric || ${3:-} == --assistant || ${3:-} == --resident ]]; then
    # The private labs share a boot chain. Assistant and Resident use separate state volumes.
    # 隔离实验复用 PC 启动链。助理实验与常驻实验使用独立持久盘。
    fabric=distribution/fabric
    sources=()
    if [[ $3 == --assistant || $3 == --resident ]]; then
        assistant=distribution/assistant
        mkdir "$root/persist"
        target=$assistant
        if [[ $3 == --resident ]]; then
            target=distribution/resident
            # Only the guest package enters the image. / 镜像只装入来宾运行模块。
            /usr/bin/python3 -IB - "$root" <<'PY'
from pathlib import Path
import sys

sys.path.insert(0, str(Path("distribution/fabric").resolve()))
import image_pack

root = Path(sys.argv[1])
image_pack.EXTENSIONS += ("_multiprocessing", "_posixshmem")
image_pack.package(root, assistant=True)
resident = Path("distribution/resident")
image_pack.guest_code(resident, root / resident, (
    "__init__", "guest", "core", "network", "assistant", "panel", "indicator", "identity",
))
PY
            /usr/bin/python3 -B -m distribution.resident.panel "$root/$target"
        else
            /usr/bin/python3 -IB "$fabric/image_pack.py" "$root" --assistant
        fi
        install -m 0755 "$target/init.sh" "$root/init"
        /usr/bin/python3 -B "$assistant/assets.py" "$root/$assistant"
        inputs=("$pc"/{build.sh,disk.py,Dockerfile} "$fabric"/{image_pack.py,panel_assets.py}
                "$assistant/assets.py" "$target"/{init.sh,image.sh})
        for module in "$root"/distribution/*/*.py; do sources+=("${module#"$root/"}"); done
    else
        install -m 0755 "$fabric/init.sh" "$root/init"
        /usr/bin/python3 -IB "$fabric/image_pack.py" "$root"
        inputs=("$pc"/{build.sh,disk.py,Dockerfile} "$fabric"/{init.sh,image_pack.py,image.sh,panel_assets.py})
        /usr/bin/python3 -B "$fabric/panel_assets.py" "$root/fabric"
        for module in "$root"/fabric/*.py; do sources+=("$fabric/${module##*/}"); done
    fi
    inputs+=(/usr/share/fonts/truetype/wqy/wqy-microhei.ttc)
    gcc -std=gnu11 -static -O2 -Wall -Wextra -Werror "$fabric/route.c" -o "$root/bin/fabric-route"
    inputs+=("$fabric/route.c" distribution/constellation/{meminfo.h,node.h} "$pc"/{live.h,query.c})
else
    install -m 0755 "$pc/init.sh" "$root/init"
    inputs=("$pc"/{build.sh,init.sh,live.h,system_status.h,disk.py,Dockerfile})
    sources=("$pc/guest.c")
    flags=(-std=gnu11 -static -O2 -Wall -Wextra -I"$out")
    if [[ -f $pc/font.py ]]; then
        python3 -B "$pc/font.py" "$out/font.h"
        inputs+=("$pc/font.py" /usr/share/fonts/truetype/wqy/wqy-microhei.ttc)
    fi
    if [[ -f $pc/ui.c ]]; then
        sources+=("$pc/ui.c")
        flags+=(-DPAOS_GUI)
    fi
    # The same low-privilege worker survives UI replacement.
    # 更换前端时保留同一个低权服务进程和额度。
    inputs+=("$pc/session.h" "$pc/sessiond.c" "$pc/query.c")
    gcc -std=gnu11 -static -O2 -Wall -Wextra -DPAOS_QUERY \
        "$pc/sessiond.c" "$pc/query.c" -o "$root/bin/sessiond"
    flags+=(-DPAOS_QUERY -DPAOS_SESSION)
    if [[ $# == 3 ]]; then
        # Test image only. Production input and code paths stay unchanged.
        # 仅故障镜像链接测试函数，正式候选没有可触发的运行时开关。
        [[ -f $pc/ui.c ]] || fail 'crash fixture requires graphics'
        sources+=("$pc/crash_fixture.c")
        flags+=(-Wl,--wrap=pc_draw,--wrap=waitpid)
    fi
    gcc "${flags[@]}" "${sources[@]}" -o "$root/bin/guest"
fi
sha256sum "${inputs[@]}" "${sources[@]}" > "$out/inputs.sha256"
record_input() {
    local digest
    digest=$(sha256sum < "$1")
    printf '%s  %s\n' "${digest%% *}" "$2" >> "$out/inputs.sha256"
}
record_input "$kernel" "vmlinuz-$release"
record_input "$config" "config-$release"
record_input "$cli" paos
if [[ -n $preview ]]; then
    record_input "$preview" paos-runner
    record_input "$monitor" monitor.paos
    record_input "$process" process.paos
fi
record_input /bin/busybox busybox
drivers=(xhci_pci hid_generic usbhid sd_mod usb_storage bochs ahci)
lock=/usr/local/share/paos/container-build-lock.txt
if [[ $unified == yes ]]; then
    for flag in VIRTIO_PCI VIRTIO_CONSOLE; do
        grep -qx "CONFIG_$flag=y" "$config" || fail "missing $flag"
    done
    if grep -Eq '^CONFIG_(BLK_DEV_NVME|BLK_DEV_SD|ATA|MMC|USB_STORAGE|VIRTIO_BLK|VIRTIO_NET|QEMU_FW_CFG)=y$' "$config"; then
        fail 'unexpected built-in storage, network or configuration driver'
    fi
    drivers=(virtio_blk crc32c_generic ext4 virtio_net virtio_rng)
    if [[ $role == desktop ]]; then
        grep -qx CONFIG_FB_EFI=y "$config" || fail 'missing EFI framebuffer'
        grep -qx CONFIG_FW_CFG_SYSFS=m "$config" || fail 'missing modular fw_cfg'
        drivers+=(evdev xhci_pci hid_generic usbhid qemu_fw_cfg)
    fi
    record_input /usr/bin/openssl openssl
    record_input /usr/sbin/blkid blkid
elif [[ ${3:-} == --standalone ]]; then
    # GRUB has already loaded both kernel and initramfs from the removable ESP.
    # GRUB 已从可移动介质装入内核与初始内存文件系统。
    drivers=(evdev xhci_pci hid_generic usbhid)
    grep -qx CONFIG_FB_EFI=y "$config" || fail 'missing EFI framebuffer'
    if grep -Eq '^CONFIG_(BLK_DEV_NVME|BLK_DEV_SD|ATA|MMC|USB_STORAGE|VIRTIO_BLK|VIRTIO_NET|QEMU_FW_CFG)=y$' "$config"; then
        fail 'unexpected built-in storage, network or configuration driver'
    fi
elif [[ ${3:-} == --fabric || ${3:-} == --assistant || ${3:-} == --resident ]]; then
    grep -qx CONFIG_VIRTIO_CONSOLE=y "$config" || fail 'missing virtio serial support'
    drivers+=(virtio_net virtio_rng qemu_fw_cfg)
    if [[ $3 == --assistant || $3 == --resident ]]; then
        drivers+=(evdev virtio_blk crc32c_generic ext4)
        record_input /usr/bin/openssl openssl
        record_input /usr/sbin/blkid blkid
    fi
fi
if [[ ${3:-} == --fabric || ${3:-} == --assistant || ${3:-} == --resident || ${3:-} == --standalone || $unified == yes ]]; then
    if [[ ! -f $lock ]]; then
        # Do not imply that a local Linux build used the pinned CI snapshot.
        # 本地构建记录实际工具链，不能冒充 CI 快照。
        dpkg-query -W python3 python3-pil gcc libc6 busybox-static util-linux \
            cpio grub-efi-amd64-bin dosfstools mtools > "$out/local-packages.txt"
        lock=$out/local-packages.txt
    fi
fi
record_input "$lock" "${lock##*/}"
if [[ ${3:-} == --unified-edge ]]; then
    : # No framebuffer module on Edge. / Edge 不装入帧缓冲模块。
elif grep -qx CONFIG_FRAMEBUFFER_CONSOLE=m "$config"; then
    drivers+=(fbcon)
else
    grep -qx CONFIG_FRAMEBUFFER_CONSOLE=y "$config" || fail 'missing framebuffer console'
fi
for driver in "${drivers[@]}"; do
    modprobe --show-depends -S "$release" --ignore-install "$driver"
done > "$work/deps"
driver_plan "${3:-}" < "$work/deps" > "$work/plan"
if [[ ${3:-} == --standalone ]]; then
    while read -r action path; do
        case "$path" in
            */kernel/drivers/input/*|*/kernel/drivers/usb/common/*|*/kernel/drivers/usb/core/*|\
            */kernel/drivers/usb/host/*|*/kernel/drivers/hid/*|*/kernel/drivers/video/*|\
            usbcore|usb_common|hid|hid_generic|usbhid|evdev|xhci_hcd|xhci_pci|fbcon) ;;
            *) fail 'unexpected standalone driver dependency' ;;
        esac
    done < "$work/plan"
fi
: > "$root/load"
if [[ $unified == yes ]]; then : > "$root/durable-load"; fi
while read -r action path; do
    if [[ $action == builtin ]]; then
        printf 'builtin %s\n' "$path"
        continue
    fi
    name=${path##*/}
    record_input "$path" "${path#*/kernel/}"
    dest=$root/drivers/${name%%.ko*}.ko
    [[ ! -e $dest ]] || fail 'duplicate driver name'
    case $path in
        *.xz) xz -dc "$path" ;;
        *.zst) zstd -dc "$path" ;;
        *.gz) gzip -dc "$path" ;;
        *.ko) cat "$path" ;;
    esac > "$dest"
    [[ -s $dest ]] || fail 'empty driver'
    list=load
    if [[ $unified == yes ]]; then
        case "$path" in
            */kernel/drivers/firmware/qemu_fw_cfg.ko*|*/kernel/drivers/input/*|*/kernel/drivers/usb/*|*/kernel/drivers/hid/*|*/kernel/drivers/video/*)
                [[ $role == desktop ]] || fail 'unexpected Edge input or display driver' ;;
            */drivers/block/virtio_blk.ko*|*/drivers/net/virtio_net.ko*|*/drivers/net/net_failover.ko*|\
            */drivers/char/hw_random/virtio-rng.ko*|*/net/core/failover.ko*|*/crypto/crc32c_generic.ko*|\
            */fs/ext4/ext4.ko*|*/fs/jbd2/jbd2.ko*|*/fs/mbcache.ko*|*/lib/crc16.ko*) list=durable-load ;;
            *) fail 'unexpected unified driver' ;;
        esac
    fi
    printf '%s\n' "${dest#"$root"}" >> "$root/$list"
    printf '%s\n' "${path#*/kernel/}"
done < "$work/plan" > "$out/drivers.txt"

(
    cd "$root"
    find . -type f -print0 | sort -z | xargs -0 sha256sum > "$out/components.sha256"
    find . -exec touch -d "@$SOURCE_DATE_EPOCH" {} +
    find . -print0 | sort -z | cpio --null --quiet --reproducible --owner=0:0 -o -H newc
) | gzip -n > "$esp/boot/initrd.gz"

# GRUB inherits root from the removable EFI device. No disk search or menu.
# 仅使用固件加载本程序的设备，不搜索其他磁盘。
cat > "$efi/grub.cfg" <<'CFG'
set gfxpayload=keep
linux /boot/vmlinuz console=tty0 console=ttyS0,115200n8 quiet loglevel=3 rdinit=/init panic=-1
initrd /boot/initrd.gz
boot
halt
CFG
if [[ ${3:-} == --standalone || $unified == yes ]]; then
    mode='set paos_mode=PAOS_STANDALONE'
    if [[ $3 == --unified ]]; then mode='set paos_mode=PAOS_UNIFIED'; fi
    if [[ $3 == --unified-edge ]]; then mode='set paos_mode=PAOS_UNIFIED_EDGE'; fi
    sed -i -e "1i $mode" \
           -e '/^linux /s/console=ttyS0,115200n8 quiet loglevel=3/quiet loglevel=0/' \
           -e '/^linux /s/panic=-1/panic=0 efi=noruntime consoleblank=0 vt.global_cursor_default=0/' "$efi/grub.cfg"
elif [[ ${3:-} == --assistant || ${3:-} == --resident ]]; then
    sed -i '/^linux /s/$/ vt.global_cursor_default=0/' "$efi/grub.cfg"
fi
grub-mkimage -O x86_64-efi -p /EFI/BOOT -c "$efi/grub.cfg" -o "$efi/BOOTX64.EFI" \
    part_gpt fat normal linux boot halt all_video efi_gop video video_fb gzio
find "$esp" -exec touch -d "@$SOURCE_DATE_EPOCH" {} +
python3 -B "$pc/disk.py" "$esp" "$out/paos-live-x86_64.img"
(
    cd "$out"
    [[ $(stat -c %s paos-live-x86_64.img) == 201326592 ]] || fail 'unexpected image size'
    printf 'kernel=%s\nepoch=%s\ndrivers=%s\n' "$release" "$SOURCE_DATE_EPOCH" "${drivers[*]}" > manifest.txt
    sha256sum esp/EFI/BOOT/{BOOTX64.EFI,grub.cfg} esp/boot/{vmlinuz,initrd.gz} \
        manifest.txt drivers.txt components.sha256 inputs.sha256 paos-live-x86_64.img > image.sha256
    sha256sum --check --quiet image.sha256
)
