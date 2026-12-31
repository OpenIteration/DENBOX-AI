// DENBOX Browser: a plain WebKit window that the DENBOX agent can read and use, and that the owner can always take over.
// It takes one JSON request per line on stdin and answers on stdout. The rules about what the agent may do are in browse.py;
// this program adds the ones only a browser can keep: https only, no private addresses, no leaving the allowed sites.
import AppKit
import WebKit
import UniformTypeIdentifiers

signal(SIGPIPE, SIG_IGN)
let test = ProcessInfo.processInfo.environment["DENBOX_BROWSER_TEST"]   // a folder: local pages are allowed and panels answer themselves
let quiet = ProcessInfo.processInfo.environment["DENBOX_BROWSER_QUIET"] == "1"   // reads for an answer in a chat: nobody sees the window until the person presses “Show the page”
func emit(_ v: [String: Any]) {
    // An answer that cannot be written down, because of a text from the page, is answered all the same, so that DENBOX does not wait for it.
    guard let d = (try? JSONSerialization.data(withJSONObject: v)) ?? v["id"].flatMap({ try? JSONSerialization.data(withJSONObject: ["id": $0, "unreadable": true]) }) else { return }
    FileHandle.standardOutput.write(d + Data([10]))
}
/// Words from a page or of a file in one of our sentences: in one line, and nothing in them ends our quotation marks.
func quoted(_ t: String, _ most: Int = 300) -> String {
    let line = String(t.map { "“”„‟".contains($0) ? "\"" : $0.isNewline ? " " : $0 }); return "“" + line.prefix(most) + (line.count > most ? "…" : "") + "”"
}
func sameSite(_ a: String, _ b: String) -> Bool {
    let x = a.hasPrefix("www.") ? String(a.dropFirst(4)) : a, y = b.hasPrefix("www.") ? String(b.dropFirst(4)) : b
    return x == y || x.hasSuffix("." + y) || y.hasSuffix("." + x)
}

final class Browser: NSObject, NSApplicationDelegate, NSWindowDelegate, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate, NSTextFieldDelegate {
    var window: NSWindow!, view: WKWebView!, field = NSTextField(), bar = NSTextField(labelWithString: ""), stopper = NSButton()
    let world = WKContentWorld.world(name: "denbox")
    let script = try! String(contentsOf: Bundle.main.url(forResource: "page", withExtension: "js")!, encoding: .utf8)
    var status = 0   // what the site answered with, for the newest page
    var allowed: [String] = [], working = false, touched = Date.distantPast, blocked = "", notes: [String] = [], failed = "", ready = false, waiting: [[String: Any]] = []
    var saving: [ObjectIdentifier: Saving] = [:], settled: Set<ObjectIdentifier> = []   // settled: downloads that were ended here, with a word about why
    var watches: [NSKeyValueObservation] = [], committed: URL?
    // hand: the window is the person's, because no task runs or it is paused. way: a page is on its way that the agent (1) or the person (2) began.
    var hand = false, way = 0, begun = 0, resend = false, words = "", told = 0

    func applicationDidFinishLaunching(_ n: Notification) {
        let c = WKWebViewConfiguration(); c.websiteDataStore = .nonPersistent(); c.preferences.javaScriptCanOpenWindowsAutomatically = false
        // There is one window only. A form meant for a second one is sent from here, with what is in it.
        c.userContentController.addUserScript(WKUserScript(source: "addEventListener('submit', e => { const b = e.submitter, [o, k] = b?.hasAttribute('formtarget') ? [b, 'formtarget'] : [e.target, 'target'], t = o.getAttribute(k); if (t && !/^_(self|top|parent)$/i.test(t) && ![...document.querySelectorAll('iframe,frame')].some(f => f.name === t)) o.setAttribute(k, '_self') }, true)", injectionTime: .atDocumentStart, forMainFrameOnly: true, in: world))
        view = WKWebView(frame: .zero, configuration: c); view.navigationDelegate = self; view.uiDelegate = self; view.allowsBackForwardNavigationGestures = true
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1080, height: 780), styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = "DENBOX Browser"; window.delegate = self; window.minSize = NSSize(width: 560, height: 400); window.isReleasedWhenClosed = false
        func button(_ symbol: String, _ label: String, _ action: Selector) -> NSButton {
            let b = NSButton(image: NSImage(systemSymbolName: symbol, accessibilityDescription: label)!, target: self, action: action); b.bezelStyle = .texturedRounded; b.toolTip = label; return b
        }
        field.placeholderString = "https address"; field.delegate = self; field.target = self; field.action = #selector(go); field.setAccessibilityLabel("Address"); field.lineBreakMode = .byTruncatingTail
        stopper = NSButton(title: "Stop Agent", target: self, action: #selector(stopAgent)); stopper.bezelStyle = .rounded; stopper.bezelColor = .systemRed; stopper.isHidden = true
        let top = NSStackView(views: [button("chevron.left", "Back", #selector(back)), button("chevron.right", "Forward", #selector(forward)), button("arrow.clockwise", "Reload", #selector(reload)), field, stopper])
        top.edgeInsets = NSEdgeInsets(top: 8, left: 10, bottom: 8, right: 10); field.setContentHuggingPriority(.init(1), for: .horizontal)
        bar.alignment = .center; bar.backgroundColor = .controlAccentColor; bar.textColor = .white; bar.drawsBackground = true; bar.isHidden = true; bar.font = .systemFont(ofSize: 12, weight: .medium); bar.lineBreakMode = .byTruncatingTail
        bar.setContentCompressionResistancePriority(.init(1), for: .horizontal)
        let all = NSStackView(views: [top, bar, view]); all.orientation = .vertical; all.spacing = 0; all.alignment = .leading
        for v in [top, bar, view!] { v.widthAnchor.constraint(equalTo: all.widthAnchor).isActive = true }
        view.setContentHuggingPriority(.init(1), for: .vertical); window.contentView = all; menus()
        // A site can change its address and title without loading a page. Only an address of the site that is shown is taken over then, not one still on its way.
        watches = [view.observe(\.url) { [weak self] v, _ in
            guard let self, let u = v.url, let c = self.committed, u.scheme == c.scheme, u.host == c.host, u.port == c.port, self.field.currentEditor() == nil else { return }
            self.field.stringValue = u.absoluteString
        }, view.observe(\.title) { [weak self] v, _ in self?.window.title = (v.title ?? "").isEmpty ? "DENBOX Browser" : v.title! }]
        // Only real mouse and key presses in this window count as the owner acting.
        NSEvent.addLocalMonitorForEvents(matching: [.leftMouseDown, .keyDown]) { e in if e.window === self.window { self.touched = Date() }; return e }
        if quiet { hide() } else if test != nil { window.orderBack(nil) } else { window.center(); window.orderFront(nil) }
        var rules = [#"^https?://127\."#, #"^https?://0\."#, #"^https?://10\."#, #"^https?://192\.168\."#, #"^https?://169\.254\."#, #"^https?://172\.1[6-9]\."#, #"^https?://172\.2[0-9]\."#, #"^https?://172\.3[01]\."#, #"^https?://\["#, #"^https?://localhost[:/]"#, #"^https?://[^/]*\.local[:/]"#, #"^wss?://127\."#, #"^wss?://localhost[:/]"#]
        if test != nil { rules = [#"^https?://blocked\.invalid"#] }
        let json = String(data: try! JSONSerialization.data(withJSONObject: rules.map { ["trigger": ["url-filter": $0], "action": ["type": "block"]] }), encoding: .utf8)!
        WKContentRuleListStore.default().compileContentRuleList(forIdentifier: "private", encodedContentRuleList: json) { list, e in
            guard let list else { emit(["event": "broken", "why": "The page rules could not be loaded."]); exit(4) }
            self.view.configuration.userContentController.add(list); self.ready = true
            let q = self.waiting; self.waiting = []; for r in q { self.take(r) }
        }
    }
    /// Drawn like any window, so that pages show all they have, but see-through, behind everything and out of the way of the mouse.
    func hide() { window.alphaValue = 0; window.ignoresMouseEvents = true; window.hasShadow = false; window.collectionBehavior = [.transient, .ignoresCycle]; window.orderBack(nil) }
    func reveal() {
        guard window.alphaValue == 0 else { return }
        window.alphaValue = 1; window.ignoresMouseEvents = false; window.hasShadow = true; window.collectionBehavior = []; window.center(); app.setActivationPolicy(.regular)
    }
    func menus() {
        let main = NSMenu()
        func add(_ title: String, _ items: [(String, Selector, String, AnyObject?)]) {
            let m = NSMenu(title: title); for (n, s, k, t) in items { let i = m.addItem(withTitle: n, action: s, keyEquivalent: k); i.target = t }
            let i = NSMenuItem(); i.submenu = m; main.addItem(i)
        }
        add("DENBOX Browser", [("Stop Agent", #selector(stopAgent), ".", self), ("Close Window", #selector(NSWindow.performClose(_:)), "w", nil), ("Quit", #selector(NSApplication.terminate(_:)), "q", nil)])
        add("Edit", [("Undo", Selector(("undo:")), "z", nil), ("Cut", #selector(NSText.cut(_:)), "x", nil), ("Copy", #selector(NSText.copy(_:)), "c", nil), ("Paste", #selector(NSText.paste(_:)), "v", nil), ("Select All", #selector(NSText.selectAll(_:)), "a", nil)])
        NSApp.mainMenu = main
    }
    @objc func back() { touched = Date(); view.goBack() }
    @objc func forward() { touched = Date(); view.goForward() }
    @objc func reload() { touched = Date(); view.reload() }
    @objc func stopAgent() { emit(["event": "stop"]) }
    @objc func go() {
        touched = Date(); var t = field.stringValue.trimmingCharacters(in: .whitespaces); if t.isEmpty { return }
        if !t.contains("://") { t = "https://" + t }
        if let u = URL(string: t) { view.load(URLRequest(url: u)) }; window.makeFirstResponder(view)
    }
    func windowWillClose(_ n: Notification) { dropDownloads(); emit(["event": "closed"]); exit(0) }
    func applicationShouldTerminateAfterLastWindowClosed(_ a: NSApplication) -> Bool { true }
    func applicationWillTerminate(_ n: Notification) { dropDownloads(); emit(["event": "closed"]) }   // Quit ends a task like closing the window
    func dropDownloads() { for s in saving.values { s.drop() }; saving = [:] }
    /// Closing and quitting stop a download, so that is asked first.
    func leave(_ done: @escaping (Bool) -> Void) {
        if test != nil { return done(true) }
        let a = NSAlert(); a.messageText = "A download is not finished"; a.informativeText = "Closing now stops it. A file that has the same name stays as it is."
        a.addButton(withTitle: "Keep Downloading"); a.addButton(withTitle: "Stop Download"); a.beginSheetModal(for: window) { done($0 == .alertSecondButtonReturn) }
    }
    func windowShouldClose(_ w: NSWindow) -> Bool {
        if saving.isEmpty { return true }
        leave { if $0 { w.close() } }; return false
    }
    func applicationShouldTerminate(_ a: NSApplication) -> NSApplication.TerminateReply {
        if saving.isEmpty { return .terminateNow }
        leave { a.reply(toApplicationShouldTerminate: $0) }; return .terminateLater
    }

    /// What was stopped, for whoever looks at the window. The line about the agent comes back after it.
    func show(_ t: String) {
        bar.stringValue = t; bar.isHidden = false; told += 1; let n = told
        DispatchQueue.main.asyncAfter(deadline: .now() + 15) { if n == self.told { self.told = 0; self.bar.stringValue = self.words; self.bar.isHidden = self.words.isEmpty } }
    }
    func again(_ done: @escaping (Bool) -> Void) {
        if let test { return done(FileManager.default.fileExists(atPath: test + "/again")) }
        let a = NSAlert(); a.messageText = "Send this form again?"; a.informativeText = "This page is the answer to a form that was sent. Loading it again sends the form once more. That can be a second order or payment."
        a.addButton(withTitle: "Do Not Send"); a.addButton(withTitle: "Send Again"); a.beginSheetModal(for: window) { done($0 == .alertSecondButtonReturn) }
    }

    // ---- where pages may go
    func plain(_ u: URL) -> Bool {
        if test != nil, u.scheme == "http", ["127.0.0.1", "localhost"].contains(u.host ?? "") { return true }
        guard u.scheme == "https", var h = u.host?.lowercased(), u.user == nil, u.port == nil || u.port == 443 else { return false }
        if h.hasSuffix(".") { h.removeLast() }   // the same name, written out in full
        return h.contains(".") && h.range(of: #"^[0-9.]+$|:|\.(local|localhost|internal|lan|home|arpa|onion)$"#, options: .regularExpression) == nil
    }
    func webView(_ v: WKWebView, decidePolicyFor a: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let u = a.request.url else { return decisionHandler(.cancel) }
        // A download from a frame follows the same rules as one from the page itself.
        if let f = a.targetFrame, !f.isMainFrame, !a.shouldPerformDownload { return decisionHandler(["https", "about", "data", "blob"].contains(u.scheme ?? "") || plain(u) ? .allow : .cancel) }
        if u.absoluteString == "about:blank" { return decisionHandler(.allow) }
        // A file that the page puts together itself. Where it goes is the owner's choice, as with every download.
        let source: WKFrameInfo? = a.sourceFrame, from = source?.securityOrigin.protocol
        if madeByPage(u.scheme, download: a.shouldPerformDownload, from: test != nil && from == "http" && ["127.0.0.1", "localhost"].contains(source?.securityOrigin.host ?? "") ? "https" : from) { return decisionHandler(.download) }
        let sends = a.request.httpMethod.map { $0 != "GET" } ?? false
        guard plain(u) else {
            blocked = u.scheme == "http" ? "an unprotected http page" : "an address that is not a public https page"
            show("Stopped: the page wanted to open \(blocked)." + (sends ? " Nothing was sent." : "")); return decisionHandler(.cancel)
        }
        // What the person began goes on for as long as it takes, also after the agent works again.
        let owner = !working && (hand || way == 2 || Date().timeIntervalSince(touched) < 5), host = u.host!.lowercased()
        if !owner && !allowed.contains(where: { sameSite($0, host) }) {
            blocked = host; show("Stopped: the page wanted to go to \(host), which is not allowed in this task."); return decisionHandler(.cancel)
        }
        if a.targetFrame == nil {
            decisionHandler(.cancel)
            if sends { notes.append("The page wanted to send a form to a second window, which this browser does not have. Nothing was sent."); show("The page wanted to send this to a second window, which DENBOX Browser does not have. Nothing was sent.") } else { view.load(a.request) }
            return
        }
        let go = { self.begun = owner ? 2 : 1; decisionHandler(a.shouldPerformDownload ? .download : .allow) }
        guard a.navigationType == .formResubmitted else { return go() }
        if !owner { resend = true; notes.append("Loading that page again would send its form again, so it was not done."); return decisionHandler(.cancel) }
        again { $0 ? go() : decisionHandler(.cancel) }
    }
    func webView(_ v: WKWebView, decidePolicyFor r: WKNavigationResponse, decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void) {
        if r.isForMainFrame { status = (r.response as? HTTPURLResponse)?.statusCode ?? 0 }
        let h = (r.response as? HTTPURLResponse)?.value(forHTTPHeaderField: "Content-Disposition") ?? ""
        decisionHandler(r.isForMainFrame && (!r.canShowMIMEType || h.lowercased().hasPrefix("attachment")) ? .download : .allow)
    }
    func webView(_ v: WKWebView, didStartProvisionalNavigation n: WKNavigation!) { way = begun }
    func webView(_ v: WKWebView, didCommit n: WKNavigation!) { failed = ""; way = 0; committed = v.url; field.stringValue = v.url?.absoluteString ?? "" }
    func webView(_ v: WKWebView, didFinish n: WKNavigation!) { field.stringValue = v.url?.absoluteString ?? ""; window.title = (v.title ?? "").isEmpty ? "DENBOX Browser" : v.title! }
    func fail(_ e: Error) { let e = e as NSError; if e.code != NSURLErrorCancelled { way = 0 }; if e.code != NSURLErrorCancelled && e.code != 102 { failed = e.localizedDescription } }
    func webView(_ v: WKWebView, didFail n: WKNavigation!, withError e: Error) { fail(e) }
    func webView(_ v: WKWebView, didFailProvisionalNavigation n: WKNavigation!, withError e: Error) { fail(e) }
    func webViewWebContentProcessDidTerminate(_ v: WKWebView) { failed = "The page crashed." }

    // ---- what pages may ask for
    func webView(_ v: WKWebView, createWebViewWith c: WKWebViewConfiguration, for a: WKNavigationAction, windowFeatures f: WKWindowFeatures) -> WKWebView? {
        if a.targetFrame == nil, let u = a.request.url, !["", "about:blank"].contains(u.absoluteString) { v.load(a.request) }
        else { notes.append("The page wanted to open a second window, which this browser does not have."); show("The page wanted to open a second window, which DENBOX Browser does not have. The page here stays as it is.") }
        return nil
    }
    func webView(_ v: WKWebView, requestMediaCapturePermissionFor o: WKSecurityOrigin, initiatedByFrame f: WKFrameInfo, type: WKMediaCaptureType, decisionHandler: @escaping (WKPermissionDecision) -> Void) { notes.append("The page asked for the camera or microphone and was refused."); decisionHandler(.deny) }
    func say(_ text: String, _ f: WKFrameInfo, _ buttons: [String], _ done: @escaping (Bool) -> Void) {
        // While the agent works, a question from the page is answered no and reported. The owner can repeat the step by hand.
        if working || test != nil { notes.append("The page showed a message: " + quoted(text) + (buttons.count > 1 ? " It was answered with Cancel." : "")); return done(false) }
        let a = NSAlert(); a.messageText = "Message from \(f.securityOrigin.host)"; a.informativeText = String(text.prefix(2000)); for b in buttons { a.addButton(withTitle: b) }
        a.beginSheetModal(for: window) { done($0 == .alertFirstButtonReturn) }
    }
    func webView(_ v: WKWebView, runJavaScriptAlertPanelWithMessage m: String, initiatedByFrame f: WKFrameInfo, completionHandler: @escaping () -> Void) { say(m, f, ["OK"]) { _ in completionHandler() } }
    func webView(_ v: WKWebView, runJavaScriptConfirmPanelWithMessage m: String, initiatedByFrame f: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) { say(m, f, ["OK", "Cancel"], completionHandler) }
    func webView(_ v: WKWebView, runJavaScriptTextInputPanelWithPrompt m: String, defaultText d: String?, initiatedByFrame f: WKFrameInfo, completionHandler: @escaping (String?) -> Void) { notes.append("The page asked for typed input and got none."); completionHandler(nil) }
    func webView(_ v: WKWebView, runOpenPanelWith p: WKOpenPanelParameters, initiatedByFrame f: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        let o = NSOpenPanel(); o.allowsMultipleSelection = p.allowsMultipleSelection; o.canChooseDirectories = p.allowsDirectories; o.message = "Choose a file to give to \(f.securityOrigin.host)"
        o.beginSheetModal(for: window) { completionHandler($0 == .OK ? o.urls : nil) }
    }

    // ---- downloads: always the owner's choice, never opened, marked as coming from the internet
    func webView(_ v: WKWebView, navigationAction a: WKNavigationAction, didBecome d: WKDownload) { d.delegate = self; settled.remove(ObjectIdentifier(d)); way = 0 }
    func webView(_ v: WKWebView, navigationResponse r: WKNavigationResponse, didBecome d: WKDownload) { d.delegate = self; settled.remove(ObjectIdentifier(d)); way = 0 }
    func download(_ d: WKDownload, decideDestinationUsing r: URLResponse, suggestedFilename name: String, completionHandler: @escaping (URL?) -> Void) {
        func end() { settled.insert(ObjectIdentifier(d)); completionHandler(nil) }
        if let why = refusedBySite(r) { notes.append(why); show(why); return end() }
        func use(_ u: URL?) {
            guard let u else { notes.append("The owner did not save the file \(quoted(name))."); return end() }
            guard let s = try? Saving(u) else { notes.append("The file \(quoted(name)) could not be saved there."); show("The file could not be saved there."); return end() }
            saving[ObjectIdentifier(d)] = s; completionHandler(s.part)
        }
        if let test { return use(URL(fileURLWithPath: test).appendingPathComponent(name)) }
        notes.append("The owner was asked where to save the file \(quoted(name)).")
        let s = NSSavePanel(); s.nameFieldStringValue = name; s.message = "Save this file from \(r.url?.host ?? "the page")? It will not be opened."; s.prompt = "Save"; NSApp.activate(ignoringOtherApps: true)
        s.beginSheetModal(for: window) { use($0 == .OK ? s.url : nil) }
    }
    func downloadDidFinish(_ d: WKDownload) {
        guard let s = saving.removeValue(forKey: ObjectIdentifier(d)) else { return }
        var u = s.to
        do { try s.keep() } catch { notes.append("The file \(quoted(u.lastPathComponent)) could not be saved."); return show("The file \(quoted(u.lastPathComponent)) could not be saved.") }
        var v = URLResourceValues(); v.quarantineProperties = ["LSQuarantineAgentName": "DENBOX Browser", "LSQuarantineType": "LSQuarantineTypeWebDownload"]; try? u.setResourceValues(v)
        notes.append("Saved the file \(quoted(u.lastPathComponent)).")
        show("Saved the file \(quoted(u.lastPathComponent)).")
    }
    func download(_ d: WKDownload, didFailWithError e: Error, resumeData: Data?) {
        if settled.remove(ObjectIdentifier(d)) != nil { return }
        saving.removeValue(forKey: ObjectIdentifier(d))?.drop(); notes.append("A download did not finish."); show("A download did not finish. No file was changed.")
    }

    // ---- requests
    /// keep: an answer in which nobody looks for what happened meanwhile. It is told with the next one.
    func state(_ more: [String: Any] = [:], keep: Bool = false) -> [String: Any] {
        defer { if !keep { blocked = ""; notes = [] } }
        return ["url": view.url?.absoluteString ?? "", "title": String((view.title ?? "").prefix(200)), "blocked": blocked, "notes": notes, "failed": failed, "status": status].merging(more) { $1 }
    }
    func settle(_ least: Double, _ done: @escaping () -> Void) {
        let began = Date()
        func look() { let t = Date().timeIntervalSince(began); if t > 25 || t > least && !view.isLoading { done() } else { DispatchQueue.main.asyncAfter(deadline: .now() + 0.1, execute: look) } }
        look()
    }
    func js(_ args: [String: Any], _ done: @escaping ([String: Any]) -> Void) {
        let a = ["op": "", "ref": 0, "value": "", "expect": "", "secrets": ""].merging(args) { $1 }
        view.callAsyncJavaScript(script, arguments: a, in: nil, in: world) { r in
            switch r { case .success(let v): done(v as? [String: Any] ?? [:]); case .failure: done(["left": true]) }   // the page changed under the script
        }
    }
    func take(_ q: [String: Any]) {
        guard ready else { waiting.append(q); return }
        let id = q["id"] ?? 0, op = q["op"] as? String ?? "", reply = { (v: [String: Any]) in self.working = false; emit(v.merging(["id": id]) { $1 }) }
        let step = ["open", "back", "click", "enter", "fill"].contains(op)
        if !view.isLoading { way = 0 }
        if way == 2 && (step || ["read", "describe", "form", "shot"].contains(op)) {   // the agent waits for what the person sent or opened
            let since = q["since"] as? Date ?? Date()
            if Date().timeIntervalSince(since) < 30 { return DispatchQueue.main.asyncAfter(deadline: .now() + 0.1) { self.take(q.merging(["since": since]) { $1 }) } }
            if step { return reply(["pending": true]) }
            notes.append("The page that the owner opened is still loading.")
        }
        if let a = q["allow"] as? [String] { allowed = a }
        if step { resend = false; if !blocked.isEmpty { notes.append("Before this step the page tried to go to \(blocked), which was stopped."); blocked = "" } }
        let given = q.filter { !["id", "allow", "since"].contains($0.key) }
        switch op {
        case "open":
            working = true; failed = ""; view.load(URLRequest(url: URL(string: q["url"] as? String ?? "about:blank")!)); settle(0.8) { reply(self.state()) }
        case "back":
            working = true; failed = ""; let can = view.canGoBack; view.goBack(); settle(0.8) { reply(self.state(["can": can && !self.resend])) }
        case "read", "describe", "words", "form": js(given) { reply(self.state($0, keep: op != "read")) }
        case "click", "enter", "fill":
            working = true; js(given) { r in self.settle(op == "fill" ? 0.3 : 1) { reply(self.state(r)) } }
        case "shot":
            view.takeSnapshot(with: nil) { image, _ in
                let png = image?.tiffRepresentation.flatMap { NSBitmapImageRep(data: $0) }?.representation(using: .png, properties: [:])
                try? png?.write(to: URL(fileURLWithPath: q["path"] as? String ?? "/dev/null")); reply(self.state(["ok": png != nil]))
            }
        case "busy":
            words = q["text"] as? String ?? ""; hand = q["hand"] as? Bool ?? false; stopper.isHidden = words.isEmpty
            if told == 0 { bar.stringValue = words; bar.isHidden = words.isEmpty }; reply([:])
        case "front": reveal(); NSApp.activate(ignoringOtherApps: true); window.makeKeyAndOrderFront(nil); reply([:])
        case "test" where test != nil:   // what the owner would do by hand
            if q["look"] != nil { return reply(["bar": bar.isHidden ? "" : bar.stringValue, "at": view.url?.absoluteString ?? ""]) }
            touched = Date()
            if let s = q["press"] as? String { view.evaluateJavaScript("document.querySelector('\(s)').click()") { _, _ in reply([:]) } } else if q["reload"] != nil { reload(); reply([:]) }
            else { view.load(URLRequest(url: URL(string: q["url"] as! String)!)); settle(0.8) { reply(self.state()) } }
        default: reply(["unknown": op])
        }
    }
}

let app = NSApplication.shared, browser = Browser()
app.delegate = browser; app.setActivationPolicy(test != nil || quiet ? .accessory : .regular)
Thread.detachNewThread {
    while let line = readLine() { if let v = try? JSONSerialization.jsonObject(with: Data(line.utf8)) as? [String: Any] { DispatchQueue.main.async { browser.take(v) } } }
    DispatchQueue.main.sync { browser.dropDownloads() }
    exit(0)   // DENBOX has quit
}
app.run()
