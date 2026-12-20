"""Host-only explicit enrollment for one trusted isolated boot.
只供宿主为单轮受信隔离实验显式登记设备。
"""

import json
import os
from pathlib import Path
import ssl
import stat
import subprocess
from tempfile import TemporaryDirectory

if __package__:
    from .trust import PEERS, fingerprint
else:
    from trust import PEERS, fingerprint


def provision(directory: Path, *, approve: bool) -> None:
    """Issue one disposable credential per role inside a caller-owned scratch directory."""
    if approve is not True:
        raise PermissionError("explicit lab pairing required")
    directory.mkdir(mode=0o700, exist_ok=True)
    info = directory.lstat()
    if (info.st_mode != stat.S_IFDIR | 0o700 or info.st_uid != os.geteuid()
            or any(directory.iterdir())):
        raise PermissionError("expected private empty directory")

    with TemporaryDirectory(dir=directory) as workspace:
        folder = Path(workspace)

        def issue(name: str, serial: int, extensions: str, *args: str):
            (folder / "cert.cnf").write_text(
                "[req]\ndistinguished_name = dn\n[dn]\n[profile]\n"
                "subjectKeyIdentifier=hash\n" + extensions, encoding="ascii")
            subprocess.run(
                ["/usr/bin/openssl", "req", "-config", "cert.cnf", "-new", "-x509",
                 "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-noenc",
                 "-extensions", "profile", "-sha256", "-days", "1", "-set_serial", str(serial),
                 "-subj", f"/CN={name}", "-keyout", name + ".key", "-out", name + ".crt", *args],
                check=True, timeout=10, cwd=folder, umask=0o077,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                env={"OPENSSL_CONF": "cert.cnf"})

        issue("ca", 1, "basicConstraints=critical,CA:true,pathlen:0\n"
              "keyUsage=critical,keyCertSign\n")
        pins = {}
        for serial, role in enumerate(PEERS, 2):
            issue(role, serial, "basicConstraints=critical,CA:false\n"
                  "keyUsage=critical,digitalSignature\nauthorityKeyIdentifier=keyid:always\n"
                  "extendedKeyUsage=critical,clientAuth,serverAuth\n"
                  f"subjectAltName=DNS:{role}.paos.invalid\n", "-CA", "ca.crt", "-CAkey", "ca.key")
            cert = (folder / (role + ".crt")).read_text(encoding="ascii")
            pins[role] = fingerprint(ssl.PEM_cert_to_DER_cert(cert))

        for role, peers in PEERS.items():
            dest = directory / role
            dest.mkdir(mode=0o700)
            manifest = {"local": [role, pins[role]], "peers": {p: pins[p] for p in peers}}
            for name, data in (
                ("ca.crt", (folder / "ca.crt").read_bytes()),
                ("peer.crt", (folder / (role + ".crt")).read_bytes()),
                ("peer.key", (folder / (role + ".key")).read_bytes()),
                ("pins.json", json.dumps(manifest, sort_keys=True).encode("ascii")),
            ):
                with (dest / name).open("xb") as stream:
                    os.fchmod(stream.fileno(), 0o600)
                    stream.write(data)
