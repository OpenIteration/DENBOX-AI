"""The menu bar of the app, built by the app's own lines from studio.py. No window is opened and nothing is chosen."""
import pathlib
import AppKit as A
src = (pathlib.Path.cwd() / 'studio.py').read_text(); part = src[src.index('menu=A.NSMenu.new()\ndef command('):src.index('app.setMainMenu_(menu)')]
space = dict(A=A, delegate=None, app=A.NSApplication.sharedApplication(), flightitem=[]); exec(part, space)
got = {}
for top in space['menu'].itemArray():
    m = top.submenu(); got[m.title()] = {i.title(): (str(i.action()), str(i.keyEquivalent()), i.keyEquivalentModifierMask() if i.keyEquivalent() else 0) for i in m.itemArray() if not i.isSeparatorItem()}
C, O = A.NSEventModifierFlagCommand, A.NSEventModifierFlagOption
assert got['DENBOX AI']['Hide DENBOX AI'] == ('hide:', 'h', C) and got['DENBOX AI']['Hide Others'] == ('hideOtherApplications:', 'h', C | O) and got['DENBOX AI']['Show All'][0] == 'unhideAllApplications:', got['DENBOX AI']
assert got['Window']['Minimize'] == ('performMiniaturize:', 'm', C) and got['Window']['Zoom'][0] == 'performZoom:' and space['app'].windowsMenu().title() == 'Window', got
assert got['DENBOX AI']['Quit DENBOX AI'][:2] == ('terminate:', 'q') and list(got)[-1] == 'Help'
news, told = src[src.index('def flightnews():'):src.index('def visit(url):')], []; now = {}
space.update(flying=lambda: dict(now), send=told.append, AppHelper=type('H', (), {'callAfter': staticmethod(lambda f: f())})); exec(news, space); item, = space['flightitem']; assert item.title() == 'Flight Mode' and str(item.representedObject()) == 'flightPress()'
for on, left, mark in ((True, [], A.NSControlStateValueOn), (True, ['an open terminal'], A.NSControlStateValueMixed), (False, [], A.NSControlStateValueOff)):
    now.update(on=on, left=left); space['flightnews'](); assert item.state() == mark and told[-1] == {'flight': dict(on=on, left=left)}, (on, left, item.state())
print('PASS the menu bar: Flight Mode has a tick when it is on, a dash while something is still connected; hide, minimise and zoom as in every Mac app')
