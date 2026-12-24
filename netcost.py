"""Whether the connection of this Mac may cost money or is to be spared, as macOS knows it: a phone's hotspot counts as expensive, Low Data Mode as
constrained. It asks macOS only and sends nothing. If macOS does not answer within half a second, nothing is claimed."""
import threading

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
