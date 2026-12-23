// onlythese OUT.mp4 X Y W H PIDS : records a part of the main display, but only the windows of the processes listed in the file PIDS (one number a line,
// read again all the time). Everything else, such as the desktop, the menu bar and other apps, is not asked for and not in the picture. No sound, no pointer.
// It ends when OUT.mp4.stop exists. Every window it took is written to OUT.mp4.windows, with the time on the clock that all programs of this Mac share.
import ScreenCaptureKit
import AVFoundation
import AppKit
_ = NSApplication.shared
let A = CommandLine.arguments, out = A[1], n = A[2...5].map { Double($0)! }, area = CGRect(x: n[0], y: n[1], width: n[2], height: n[3]), list = A[6]
FileManager.default.createFile(atPath: out + ".windows", contents: nil); let told = FileHandle(forWritingAtPath: out + ".windows")!
func say(_ t: String) { told.write(String(format: "%.6f %@\n", CACurrentMediaTime(), t).data(using: .utf8)!) }
final class Done: NSObject, SCRecordingOutputDelegate, SCStreamDelegate {
    func recordingOutputDidStartRecording(_ r: SCRecordingOutput) { say("RECORDING"); print("recording"); fflush(stdout) }
    func recordingOutput(_ r: SCRecordingOutput, didFailWithError e: Error) { print("failed", e); exit(1) }
    func recordingOutputDidFinishRecording(_ r: SCRecordingOutput) { say("FINISHED"); exit(0) }
    func stream(_ s: SCStream, didStopWithError e: Error) { print("stopped", e); exit(1) }
}
func mine() async throws -> (SCDisplay, [SCWindow]) {
    let pids = Set((try? String(contentsOfFile: list, encoding: .utf8))?.split(separator: "\n").compactMap { pid_t($0) } ?? [])
    let c = try await SCShareableContent.excludingDesktopWindows(true, onScreenWindowsOnly: true)
    return (c.displays.first { $0.displayID == CGMainDisplayID() }!, c.windows.filter { w in w.owningApplication.map { pids.contains($0.processID) } ?? false }.sorted { $0.windowID < $1.windowID })
}
func names(_ w: [SCWindow]) -> String { w.map { "\($0.windowID) pid \($0.owningApplication!.processID) \($0.owningApplication!.applicationName) “\($0.title ?? "")” \($0.frame)" }.joined(separator: " ; ") }
let done = Done(); var keep: SCStream?
Task { do {
    var (display, now) = try await mine(); guard !now.isEmpty else { print("no window"); exit(2) }
    let f = SCContentFilter(display: display, including: now), c = SCStreamConfiguration(); c.sourceRect = area; c.width = Int(area.width * 2); c.height = Int(area.height * 2)
    c.minimumFrameInterval = CMTime(value: 1, timescale: 30); c.showsCursor = false; c.capturesAudio = false; c.shouldBeOpaque = true
    if #available(macOS 14.2, *) { f.includeMenuBar = false }
    let r = SCRecordingOutputConfiguration(); r.outputURL = URL(fileURLWithPath: out); r.videoCodecType = .h264; r.outputFileType = .mp4
    let s = SCStream(filter: f, configuration: c, delegate: done); keep = s; say("WINDOWS " + names(now)); try s.addRecordingOutput(SCRecordingOutput(configuration: r, delegate: done)); try await s.startCapture()
    while !FileManager.default.fileExists(atPath: out + ".stop") {
        let (_, next) = try await mine()
        if next.map(\.windowID) != now.map(\.windowID) { now = next; say("WINDOWS " + names(now)); let f = SCContentFilter(display: display, including: now); if #available(macOS 14.2, *) { f.includeMenuBar = false }; try await s.updateContentFilter(f) }
        try await Task.sleep(nanoseconds: 40_000_000)
    }
    try await s.stopCapture()
} catch { print("error", error); exit(3) } }
NSApplication.shared.setActivationPolicy(.prohibited); NSApplication.shared.run()
