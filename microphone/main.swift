// DENBOX Microphone: passes microphone sound to the DENBOX app that opened it, over a private local socket.
// It stores nothing, has no network code, and quits as soon as the app closes the connection.
// Started with "write" it sends no sound but words: the speech recognition of macOS writes them down, only if it can do that on this Mac itself.
// Messages: one letter (J = JSON status, A = 16 kHz mono 16-bit sound), four bytes of length, then the data.
import AVFoundation
import AppKit
import Speech

let arguments = CommandLine.arguments
guard arguments.count >= 2 else { exit(2) }
signal(SIGPIPE, SIG_IGN)
let link = socket(AF_UNIX, SOCK_STREAM, 0)
var address = sockaddr_un()
address.sun_family = sa_family_t(AF_UNIX)
let path = Array(arguments[1].utf8)
guard path.count < MemoryLayout.size(ofValue: address.sun_path) else { exit(2) }
withUnsafeMutableBytes(of: &address.sun_path) { $0.copyBytes(from: path) }
let joined = withUnsafePointer(to: &address) { $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { connect(link, $0, socklen_t(MemoryLayout<sockaddr_un>.size)) } }
guard joined == 0 else { exit(3) }

let outbox = DispatchQueue(label: "send")
func deliver(_ kind: Character, _ data: Data) {
    outbox.async {
        var packet = Data([kind.asciiValue!]); var size = UInt32(data.count).bigEndian
        withUnsafeBytes(of: &size) { packet.append(contentsOf: $0) }
        packet.append(data)
        packet.withUnsafeBytes { raw in
            var sent = 0
            while sent < raw.count {
                let n = write(link, raw.baseAddress! + sent, raw.count - sent)
                if n <= 0 { exit(0) }
                sent += n
            }
        }
    }
}
func status(_ text: String) { deliver("J", try! JSONSerialization.data(withJSONObject: ["status": text])) }
func finish(_ text: String) { status(text); outbox.async { exit(0) } }

// The app sends one letter at most, D for "done talking"; the end of the connection means stop listening.
Thread.detachNewThread { var b: UInt8 = 0; while read(link, &b, 1) > 0 { if b == UInt8(ascii: "D") { DispatchQueue.main.async { close() } } }; exit(0) }

let engine = AVAudioEngine()
func listen() {
    let input = engine.inputNode, from = input.outputFormat(forBus: 0)
    guard from.sampleRate > 0, from.channelCount > 0,
          let to = AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16000, channels: 1, interleaved: true),
          let converter = AVAudioConverter(from: from, to: to) else { return finish("nodevice") }
    input.installTap(onBus: 0, bufferSize: 2048, format: from) { buffer, _ in
        let room = AVAudioFrameCount(Double(buffer.frameLength) * 16000 / from.sampleRate) + 64
        guard let out = AVAudioPCMBuffer(pcmFormat: to, frameCapacity: room) else { return }
        var given = false
        converter.convert(to: out, error: nil) { _, state in
            if given { state.pointee = .noDataNow; return nil }
            given = true; state.pointee = .haveData; return buffer
        }
        if out.frameLength > 0 { deliver("A", Data(bytes: out.int16ChannelData![0], count: Int(out.frameLength) * 2)) }
    }
    NotificationCenter.default.addObserver(forName: .AVAudioEngineConfigurationChange, object: engine, queue: .main) { _ in finish("changed") }
    do { try engine.start(); status("listening") } catch { finish("nodevice") }
}

// ---- "write": one spoken text, written down on this Mac
let writes = arguments.count > 2 && arguments[2] == "write"
let recognizer = writes || arguments.count > 2 && arguments[2] == "canwrite" ? SFSpeechRecognizer() : nil   // in the language of this Mac
let request = SFSpeechAudioBufferRecognitionRequest()
var running: SFSpeechRecognitionTask?, kept = "", now = "", last = Date(), began = Date(), closing = false
func tell(_ key: String, _ text: String) { deliver("J", try! JSONSerialization.data(withJSONObject: [key: text])) }
func said() -> String { [kept, now].filter { !$0.isEmpty }.joined(separator: " ") }
func close() {
    guard writes, !closing else { return }
    closing = true; status("writing"); engine.stop(); engine.inputNode.removeTap(onBus: 0); request.endAudio()
    DispatchQueue.main.asyncAfter(deadline: .now() + 3) { over() }   // the last words usually come at once; if they do not, what is there counts
}
func over() { tell("final", said()); outbox.async { exit(0) } }
func write() {
    guard let r = recognizer, r.supportsOnDeviceRecognition, r.isAvailable else { return finish("nospeech") }
    let input = engine.inputNode, form = input.outputFormat(forBus: 0)
    guard form.sampleRate > 0, form.channelCount > 0 else { return finish("nodevice") }
    request.requiresOnDeviceRecognition = true; request.shouldReportPartialResults = true; request.addsPunctuation = true
    running = r.recognitionTask(with: request) { result, error in DispatchQueue.main.async {
        if let result {
            let text = result.bestTranscription.formattedString
            // After a pause macOS can begin a new text: then the words before it are kept.
            if text.count * 2 < now.count, !now.lowercased().hasPrefix(text.lowercased().prefix(4)) { kept = said(); now = "" }
            if !text.isEmpty, text != now { if said().isEmpty { status("hearing") }; now = text; last = Date(); tell("partial", said()) }
            if result.isFinal, closing { over() }
        } else if error != nil { closing || !said().isEmpty ? over() : finish("nothing") }
    } }
    input.installTap(onBus: 0, bufferSize: 2048, format: form) { buffer, _ in request.append(buffer) }
    NotificationCenter.default.addObserver(forName: .AVAudioEngineConfigurationChange, object: engine, queue: .main) { _ in if !closing { finish("changed") } }
    do { try engine.start(); began = Date(); status("listening") } catch { return finish("nodevice") }
    Timer.scheduledTimer(withTimeInterval: 0.25, repeats: true) { _ in
        let quiet = Date().timeIntervalSince(last), all = Date().timeIntervalSince(began)
        if closing { return }
        if said().isEmpty ? all > 15 : quiet > 2 || all > 55 { close() }
    }
}
func mayWrite() {
    guard let r = recognizer, r.supportsOnDeviceRecognition else { return finish("nospeech") }
    switch SFSpeechRecognizer.authorizationStatus() {
    case .authorized: write()
    case .notDetermined: status("asking"); NSApplication.shared.activate(ignoringOtherApps: true); SFSpeechRecognizer.requestAuthorization { s in DispatchQueue.main.async { s == .authorized ? write() : finish("speechdenied") } }
    default: finish("speechdenied")
    }
}
func begin() { writes ? mayWrite() : listen() }

let allowed = AVCaptureDevice.authorizationStatus(for: .audio)
if arguments.count > 2 && arguments[2] == "check" {  // reports the permission without asking and without listening
    finish(["notasked", "restricted", "denied", "allowed"][min(allowed.rawValue, 3)])
} else if arguments.count > 2 && arguments[2] == "canwrite" {  // whether this Mac writes speech down by itself in its language. Asks nothing, listens to nothing
    finish(recognizer?.supportsOnDeviceRecognition == true ? "speech" : "nospeech")
} else if allowed == .authorized {
    begin()
} else if allowed == .notDetermined {
    status("asking")
    NSApplication.shared.activate(ignoringOtherApps: true)
    AVCaptureDevice.requestAccess(for: .audio) { ok in DispatchQueue.main.async { ok ? begin() : finish("denied") } }
} else {
    finish("denied")
}
NSApplication.shared.setActivationPolicy(.accessory)
NSApplication.shared.run()
