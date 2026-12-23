"""Fetches the source archives that belong on the release page beside the disk image, unchanged, and stops if one is missing or different.

    python3 -I package/sources.py <folder>

lxml's two main files hold GNU libiconv, which is under the LGPL (THIRD_PARTY_NOTICES.md). Its text asks that whoever gets the program can also get the source
of that library, and what is needed to put a changed one in: the source of lxml with its build script. Each archive has two official addresses. The
second is only asked when the first does not answer; an answer with other content ends the run."""
import hashlib, pathlib, subprocess, sys
ARCHIVES = {
    'libiconv-1.18.tar.gz': ('3b08f5f4f9b4eb82f151a7040bfd6fe6c6fb922efe4b1659c66ea933276965e8', 5822590, (
        'https://ftp.gnu.org/pub/gnu/libiconv/libiconv-1.18.tar.gz',
        'https://mirrors.kernel.org/gnu/libiconv/libiconv-1.18.tar.gz')),
    'lxml-6.2.1.tar.gz': ('6cb01e7459e7a99d0e446ef323ec4e2c50549407d606756d1ed5f3e0dc82b8c6', 4483231, (
        'https://files.pythonhosted.org/packages/7c/b6/bf9f4746ced527642368ca56a9afe7f8c640fbf672c0f3d64d90f3d4a11f/lxml-6.2.1.tar.gz',
        'https://github.com/lxml/lxml/releases/download/lxml-6.2.1/lxml-6.2.1.tar.gz'))}


def download(url, to, size):
    """True if the address answered. Only https, also after a redirect."""
    return subprocess.run(['curl', '-fsSL', '--proto', '=https', '--proto-redir', '=https', '--connect-timeout', '20', '-m', '300', '--retry', '2', '--max-filesize', str(size), '-o', str(to), url]).returncode == 0


def fetch(folder, archives=ARCHIVES, get=download):
    folder = pathlib.Path(folder); folder.mkdir(parents=True, exist_ok=True); ready = []
    def stop(why):
        for f in folder.glob('*.part'): f.unlink()
        raise SystemExit(why)
    for name, (want, size, addresses) in archives.items():
        part = folder / (name + '.part')
        for url in addresses:
            part.unlink(missing_ok=True)
            if get(url, part, size) and part.is_file(): break
            print('no answer: ' + url)
        else:
            stop('%s: no address answered' % name)
        got = hashlib.sha256(part.read_bytes()).hexdigest()
        if got != want: stop('%s from %s is not the expected file: SHA-256 %s, expected %s' % (name, url, got, want))
        ready.append((part, folder / name)); print('%s  %s  from %s' % (want, name, url))
    for part, final in ready: part.replace(final)       # only when all are right
    return [final.name for _, final in ready]


if __name__ == '__main__':
    if len(sys.argv) != 2: sys.exit(__doc__)
    fetch(sys.argv[1])
