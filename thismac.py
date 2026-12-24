"""What macOS says about this Mac: whether the connection may cost money or is to be spared (a phone's hotspot counts as expensive, Low Data Mode as
constrained), and what the graphics chip is. It asks macOS only and sends nothing. What macOS does not say is not claimed."""
import platform, re, subprocess, threading

PHONE = 'This Mac is online through a phone or another connection that may cost money.'
SPARE = 'Low Data Mode is on for this network.'
_f = {}


def _load():
    import objc
    handler = {'arguments': {1: {'callable': {'retval': {'type': b'v'}, 'arguments': {0: {'type': b'^v'}, 1: {'type': b'@'}}}}}}
    objc.loadBundleFunctions(objc.loadBundle('Network', {}, bundle_path='/System/Library/Frameworks/Network.framework', scan_classes=False), _f, [
        ('nw_path_monitor_create', b'@'), ('nw_path_monitor_start', b'v@'), ('nw_path_monitor_cancel', b'v@'), ('nw_path_monitor_set_queue', b'v@@'),
        ('nw_path_is_expensive', b'B@'), ('nw_path_is_constrained', b'B@'), ('nw_path_monitor_set_update_handler', b'v@@?', '', handler)])
    objc.loadBundleFunctions(objc.loadBundle('Foundation', {}, bundle_path='/System/Library/Frameworks/Foundation.framework', scan_classes=False), _f, [('dispatch_get_global_queue', b'@qQ')])


def costly(limit=.5):
    """A sentence for the owner, or ''."""
    try:
        if not _f: _load()
        got, there = [], threading.Event()
        def told(path): got.append((_f['nw_path_is_expensive'](path), _f['nw_path_is_constrained'](path))); there.set()
        m = _f['nw_path_monitor_create'](); _f['nw_path_monitor_set_queue'](m, _f['dispatch_get_global_queue'](0, 0)); _f['nw_path_monitor_set_update_handler'](m, told)
        _f['nw_path_monitor_start'](m); there.wait(limit); _f['nw_path_monitor_cancel'](m)
        return PHONE if got and got[0][0] else SPARE if got and got[0][1] else ''
    except Exception: return ''   # an older or changed macOS: the app goes on as if nothing were known


def chip():
    """cores: of the graphics chip. limit: GB of memory that macOS gives a program on it (Metal's recommended working set). system: main number of
    macOS. None for what cannot be read; firstrun.pick() then takes the smallest model."""
    v = dict(cores=None, limit=None, system=None)
    try: v['cores'] = int(re.search(r'"gpu-core-count" = (\d+)', subprocess.check_output(['/usr/sbin/ioreg', '-rc', 'AGXAccelerator', '-d1', '-w0'], text=True, timeout=5))[1])
    except Exception: pass
    try:
        import objc
        f = {}; objc.loadBundleFunctions(objc.loadBundle('Metal', {}, bundle_path='/System/Library/Frameworks/Metal.framework', scan_classes=False), f, [('MTLCreateSystemDefaultDevice', b'@')])
        v['limit'] = f['MTLCreateSystemDefaultDevice']().recommendedMaxWorkingSetSize() / 2**30 or None
    except Exception: pass
    try: v['system'] = int(platform.mac_ver()[0].split('.')[0])
    except ValueError: pass
    return v
