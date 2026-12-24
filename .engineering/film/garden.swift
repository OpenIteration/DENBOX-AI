// Garden Notes for the clip: a made-up app with two text fields and a slider. It writes what reaches it, and when, into app.log beside it.
import AppKit
let log = Bundle.main.bundlePath + "/../app.log"; FileManager.default.createFile(atPath: log, contents: nil); let file = FileHandle(forWritingAtPath: log)!
func note(_ t: String) { file.write(String(format: "%.6f %@\n", CACurrentMediaTime(), t).data(using: .utf8)!) }
final class D: NSObject, NSApplicationDelegate {
    var w: NSWindow!, title = NSTextField(), body = NSTextField(), heat = NSSlider(value: 5, minValue: 5, maxValue: 30, target: nil, action: nil), shown = NSTextField(labelWithString: "5 °C"), was = ""
    func applicationDidFinishLaunching(_ n: Notification) {
        func text(_ t: String, _ size: CGFloat, _ weight: NSFont.Weight = .regular) -> NSTextField { let f = NSTextField(labelWithString: t); f.font = .systemFont(ofSize: size, weight: weight); return f }
        NSApp.appearance = NSAppearance(named: .aqua); title.setAccessibilityLabel("Title"); body.setAccessibilityLabel("Note"); title.placeholderString = "Title"; body.placeholderString = "Note"
        for f in [title, body] { f.font = .systemFont(ofSize: 17); f.widthAnchor.constraint(equalToConstant: 380).isActive = true }
        heat.altIncrementValue = 1; heat.numberOfTickMarks = 26; heat.allowsTickMarkValuesOnly = true; heat.target = self; heat.action = #selector(moved); heat.setAccessibilityLabel("Greenhouse"); heat.widthAnchor.constraint(equalToConstant: 380).isActive = true
        shown.font = .monospacedDigitSystemFont(ofSize: 44, weight: .semibold)
        let v = NSStackView(views: [text("Garden Notes", 24, .bold), text("A made-up app for this recording", 13), text("New note", 15, .semibold), title, body, text("Greenhouse", 15, .semibold), shown, heat]); v.orientation = .vertical; v.alignment = .leading; v.spacing = 14
        v.setCustomSpacing(34, after: v.views[1]); v.setCustomSpacing(44, after: body); v.edgeInsets = NSEdgeInsets(top: 28, left: 30, bottom: 28, right: 30)
        let a = CommandLine.arguments.dropFirst().compactMap { Double($0) }, f = a.count == 4 ? NSRect(x: a[0], y: a[1], width: a[2], height: a[3]) : NSRect(x: 1230, y: 300, width: 440, height: 520)
        w = NSWindow(contentRect: f, styleMask: [.titled], backing: .buffered, defer: false); w.title = "Garden Notes"; w.contentView = v; w.setFrame(f, display: true); w.initialFirstResponder = nil; w.orderFrontRegardless(); w.makeFirstResponder(nil)
        let main = NSMenu(), i = NSMenuItem(), m = NSMenu(title: "Garden Notes"); m.addItem(withTitle: "Quit Garden Notes", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q"); i.submenu = m; main.addItem(i); NSApp.mainMenu = main
        Timer.scheduledTimer(withTimeInterval: 0.002, repeats: true) { _ in let now = self.title.stringValue + "|" + self.body.stringValue; if now != self.was { self.was = now; note("text " + now) } }
        note("ready")
    }
    @objc func moved() { note("heat \(Int(heat.doubleValue))"); shown.stringValue = "\(Int(heat.doubleValue)) °C" }
}
let app = NSApplication.shared, d = D(); app.delegate = d; app.setActivationPolicy(.regular); app.run()
