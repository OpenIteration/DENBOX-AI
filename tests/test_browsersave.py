"""How DENBOX Browser saves a download (browser/saving.swift): the file of the chosen name stays as it is until the new one is complete, and which files
that a page makes itself are saved. Compiles that one file with a small program of the test. No window."""
import pathlib, subprocess, tempfile
HERE = pathlib.Path(__file__).resolve().parents[1]
TRY = '''import Foundation
let here = URL(fileURLWithPath: CommandLine.arguments[1]), files = FileManager.default
func holds(_ u: URL) -> String { (try? String(contentsOf: u, encoding: .utf8)) ?? "-" }
func check(_ ok: Bool, _ name: String) { if !ok { print("FAIL " + name); exit(1) } }
let report = here.appendingPathComponent("report.txt"); try "old".write(to: report, atomically: false, encoding: .utf8)
var s = try Saving(report)
check(s.part != report && !files.fileExists(atPath: s.part.path), "a new download has a free place of its own")
try "half".write(to: s.part, atomically: false, encoding: .utf8); check(holds(report) == "old", "the old file stays while the new one comes")
s.drop(); check(holds(report) == "old" && !files.fileExists(atPath: s.part.path), "a download that stops leaves the old file and no part of itself")
s = try Saving(report); try "new".write(to: s.part, atomically: false, encoding: .utf8); try s.keep(); check(holds(report) == "new" && !files.fileExists(atPath: s.part.path), "a complete download takes the place of the old file")
let fresh = here.appendingPathComponent("fresh.txt"); s = try Saving(fresh); try "first".write(to: s.part, atomically: false, encoding: .utf8); try s.keep(); check(holds(fresh) == "first", "and gets its name where there was none")
s = try Saving(report); do { try s.keep(); check(false, "nothing to keep is an error") } catch { check(holds(report) == "new", "and then the old file stays") }
let at = URL(string: "https://made-up.example/err.json")!
for (status, saved) in [(200, true), (206, true), (404, false), (500, false), (302, false)] { check((refusedBySite(HTTPURLResponse(url: at, statusCode: status, httpVersion: nil, headerFields: nil)!) == nil) == saved, "an error is not saved as the file: \\(status)") }
check(refusedBySite(URLResponse(url: at, mimeType: nil, expectedContentLength: 1, textEncodingName: nil)) == nil, "a file without a status is saved")
for scheme in ["blob", "data"] { check(madeByPage(scheme, download: true, from: "https"), "a file that an https page makes is saved: " + scheme) }
for (scheme, download, from) in [("blob", false, "https"), ("data", false, "https"), ("data", true, "http"), ("blob", true, ""), ("blob", true, nil), ("https", true, "https"), ("file", true, "https"), ("javascript", true, "https")] as [(String, Bool, String?)] {
    check(!madeByPage(scheme, download: download, from: from), "not this: \\(scheme) \\(download) \\(from ?? "no page")")
}
print("ok")
'''
with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t); (t / 'main.swift').write_text(TRY); (t / 'files').mkdir()
    subprocess.run(['swiftc', '-swift-version', '5', '-module-cache-path', t / 'cache', HERE / 'browser/saving.swift', t / 'main.swift', '-o', t / 'try'], check=True)
    v = subprocess.run([t / 'try', t / 'files'], capture_output=True, text=True, timeout=60); assert v.returncode == 0 and v.stdout == 'ok\n', v.stdout + v.stderr
code = (HERE / 'browser/main.swift').read_text(); ask = code[code.index('func download(_ d: WKDownload, decideDestinationUsing'):]
assert ask.index('refusedBySite(r)') < ask.index('NSSavePanel()') and ask.split('func downloadDidFinish')[0].count('completionHandler(nil)') == 1 and '!f.isMainFrame, !a.shouldPerformDownload' in code
assert 'main.swift saving.swift ' in (HERE / 'browser/build.command').read_text()
print('PASS browser downloads: written aside, the old file kept until the new one is complete, files that a page makes')
