# Launch from a verified extraction on a local Windows drive. No installation.
param(
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]{0,63}\z')]
    [string]$Distribution,
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9_-]{0,31}\z')]
    [string]$Session = 'preview',
    [switch]$Resume,
    [switch]$Desktop,
    [switch]$Wire
)
$ErrorActionPreference = 'Stop'
if (-not $Distribution) { throw 'Specify -Distribution with a WSL distribution name.' }
if ($PSScriptRoot -notmatch '^[A-Za-z]:\\') { throw 'Extract to a local Windows drive.' }
$pin = (Get-FileHash -LiteralPath (Join-Path $PSScriptRoot SHA256SUMS) -Algorithm SHA256).Hash.ToLowerInvariant()

if ($Desktop) {
    if ($Wire -or $MyInvocation.ExpectingInput) { throw 'Use desktop interactively.' }
    & python.exe -I -B (Join-Path $PSScriptRoot sdk/winbridge.py) $Distribution $Session $Resume.IsPresent.ToString()
    if ($LASTEXITCODE -ne 0) { throw 'Desktop failed.' }
    return
}
# Keep stdin for the operator. Pass paths as arguments without a shell.
$bootstrap = @'
import hashlib, os, re, shutil, stat, subprocess, sys
from pathlib import Path

def check(ok, reason):
    if not ok:
        sys.exit('PAOS: ' + reason)

def regular(path):
    s = path.lstat()
    check(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and path.resolve() == path, str(path))
    return path

def private(path):
    s = path.lstat()
    check(stat.S_ISDIR(s.st_mode) and s.st_uid == os.getuid() and not s.st_mode & 0o077
          and path.resolve() == path, 'private directory required: ' + str(path))

def digest(path):
    with regular(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def start():
    windows, name, pin, resume, wire = sys.argv[1:]
    check(sys.version_info >= (3,11) and shutil.which('qemu-system-x86_64'),
          'provide Python 3.11+ and qemu-system-x86_64 in WSL')
    home = Path.home()
    check(os.getuid() and home.is_absolute() and home.resolve() == home
          and home.stat().st_uid == os.getuid() and not home.stat().st_mode & 0o022,
          'use an ordinary WSL account with a protected Linux home')
    os.umask(0o077)
    root = home / ('.paos-' + name)
    bundle = root / 'bundle'
    session = root / 'session'
    if resume == 'True':
        private(root)
        private(bundle)
        private(session)
        regular(session / 'state.img')
        source = bundle
    else:
        check(not root.exists(), 'session exists. Use -Resume or choose another name.')
        source = Path(subprocess.check_output(['wslpath','-a','-u',windows], text=True).rstrip('\n'))
        check(source.is_absolute() and source.resolve() == source, 'invalid extraction path')
    manifest = regular(source / 'SHA256SUMS').read_bytes()
    check(hashlib.sha256(manifest).hexdigest() == pin, 'different bundle manifest')
    files = {}
    for line in manifest.decode('ascii').splitlines():
        match = re.fullmatch(r'([a-f0-9]{64})  ([\w.-]+(?:/[\w.-]+)*)', line)
        check(match is not None, 'invalid manifest')
        expected, rel = match.groups()
        check(not {'.','..'}.intersection(rel.split('/')) and rel not in files and rel != 'SHA256SUMS',
              'invalid path in manifest')
        files[rel] = expected
    check({'sdk/paos.py','sdk/live.py','examples/monitor.paos','blank.img','boot.img',
           'OVMF_CODE_4M.fd','OVMF_VARS_4M.fd'} <= files.keys(), 'incomplete manifest')
    if source != bundle:
        root.mkdir(mode=0o700)
        bundle.mkdir(mode=0o700)
        with (bundle / 'SHA256SUMS').open('xb') as out:
            out.write(manifest)
    for rel, expected in files.items():
        dest = bundle / rel
        if source != bundle:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with regular(source / rel).open('rb') as stream, dest.open('xb') as out:
                shutil.copyfileobj(stream, out)
        check(digest(dest) == expected, 'checksum mismatch: ' + rel)
    os.chdir(bundle)
    print('WSL directory:', root, file=sys.stderr, flush=True)
    cmd = [sys.executable, '-I', '-B', 'sdk/paos.py']
    if wire == 'True':
        os.execv(sys.executable, cmd + ['wire','.',str(session)])
    subprocess.run(cmd + ['inspect','examples/monitor.paos'], check=True)
    os.execv(sys.executable, cmd + ['console','.',str(session)])

try:
    start()
except (ValueError, OSError, subprocess.CalledProcessError) as error:
    sys.exit(f'PAOS: {error}')
'@
$arguments = @('-d', $Distribution, '--exec', 'python3', '-I', '-B', '-c',
               $bootstrap.Replace("`r", ''), $PSScriptRoot, $Session, $pin, $Resume.IsPresent.ToString(), $Wire.IsPresent.ToString())
$wsl = Join-Path $env:SystemRoot 'System32\wsl.exe'
if ($MyInvocation.ExpectingInput) {
    $input | & $wsl @arguments
} else {
    & $wsl @arguments
}
if ($LASTEXITCODE -ne 0) { throw "WSL preview exited with code $LASTEXITCODE." }
