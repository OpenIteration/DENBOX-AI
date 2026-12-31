// DENBOX Control: reads and presses the controls of one app at a time, for the DENBOX app that opened it, over a private local socket.
// It works through macOS Accessibility and never moves the pointer. Where Accessibility sees nothing it can read the picture of the window
// (Apple Vision, on this Mac) and press one marked place in it. The stop key and button also end it here, without waiting for DENBOX. It has no network code, stores nothing but a requested window
// picture, and quits when DENBOX closes the connection. Which apps and steps are allowed is decided in control.py, with the owner; the apps that nobody may use are refused here as well.
import AppKit
import ApplicationServices
import Carbon.HIToolbox
import ScreenCaptureKit
import Vision

guard CommandLine.arguments.count >= 2 else { exit(2) }
signal(SIGPIPE, SIG_IGN)
let link = socket(AF_UNIX, SOCK_STREAM, 0)
var address = sockaddr_un(); address.sun_family = sa_family_t(AF_UNIX)
let path = Array(CommandLine.arguments[1].utf8)
guard path.count < MemoryLayout.size(ofValue: address.sun_path) else { exit(2) }
withUnsafeMutableBytes(of: &address.sun_path) { $0.copyBytes(from: path) }
guard withUnsafePointer(to: &address, { $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { connect(link, $0, socklen_t(MemoryLayout<sockaddr_un>.size)) } }) == 0 else { exit(3) }
chdir("/")   // wherever it was started: it works with whole paths, and macOS would ask the owner about a folder such as Documents
let wire = FileHandle(fileDescriptor: link), outbox = DispatchQueue(label: "send"), work = DispatchQueue(label: "work")
let hands = NSLock()   // held while a button of the mouse is down: the app is never left with half a click, however this ends
func leave() -> Never { hands.lock(); exit(0) }
func emit(_ v: [String: Any]) { outbox.async { if let d = try? JSONSerialization.data(withJSONObject: v) { do { try wire.write(contentsOf: d + Data([10])) } catch { leave() } } } }

// ---- for whom it works. macOS gives this helper permissions of its own, so it serves DENBOX AI alone. When a program runs it as a part of itself, as the
// tests do, macOS counts only what that program is allowed already, and nobody gains anything by it.
func own() -> Bool {
    typealias Asks = @convention(c) (pid_t) -> pid_t
    guard let f = dlsym(UnsafeMutableRawPointer(bitPattern: -2), "responsibility_get_pid_responsible_for_pid") else { return true }
    return unsafeBitCast(f, to: Asks.self)(getpid()) == getpid()
}
/// The program at the other end, which macOS names: the Python inside DENBOX AI, or the one of the folder this helper was built in.
func known(_ at: String, _ here: URL = Bundle.main.bundleURL) -> Bool {
    // A Python that was installed as a framework runs from another place in it than the one it is started by.
    let real = { (u: URL) -> String in let t = u.resolvingSymlinksInPath().path; return t.range(of: "^.*/Python\\.framework/Versions/[^/]+/", options: .regularExpression).map { String(t[$0]) } ?? t }
    let p = URL(fileURLWithPath: at).pathComponents
    if p.count > 6, p[p.count - 1].hasPrefix("python3"), p[(p.count - 6)..<(p.count - 1)].elementsEqual([p[p.count - 6], "Contents", "Resources", "runtime", "bin"]), p[p.count - 6].hasSuffix(".app") {
        let app = URL(fileURLWithPath: NSString.path(withComponents: Array(p[0..<(p.count - 5)])))
        return NSDictionary(contentsOf: app.appendingPathComponent("Contents/Info.plist"))?["CFBundleIdentifier"] as? String == "local.denbox.ai"
    }
    let tree = here.deletingLastPathComponent().deletingLastPathComponent()
    return ["build/runtime/bin/python3", ".venv/bin/python"].contains { FileManager.default.fileExists(atPath: tree.appendingPathComponent($0).path) && real(tree.appendingPathComponent($0)) == real(URL(fileURLWithPath: at)) }
}
func caller() -> String {
    var t = audit_token_t(), n = socklen_t(MemoryLayout<audit_token_t>.size), p = [CChar](repeating: 0, count: 4096)
    return getsockopt(link, SOL_LOCAL, LOCAL_PEERTOKEN, &t, &n) == 0 && proc_pidpath_audittoken(&t, &p, UInt32(p.count)) > 0 ? String(cString: p) : ""
}
let serves = !own() || known(caller())

// ---- apps that are left alone whoever asks. control.py has the same list and tells the owner why (tests/test_control.py compares the two).
let NEVER = [
    #"^local\.(denbox|harbor)|denbox|harbor"#,
    #"^com\.(anthropic|openai)\.|^ai\.|chatgpt|claude|codex|copilot|ollama|msty|quora\.poe|^poe$|^jan(\.ai|$)"#,
    #"terminal|iterm|warp|alacritty|kitty|ghostty|hyper|tabby|wezterm|termius|raphaelamorim|^rio$|royal.?tsx|waveterm|^wave$"#,
    #"scripteditor|automator|shortcuts|keyboardmaestro|hammerspoon|raycast|alfred|bettertouch|com\.apple\.dt\.|vscode|vscodium|cursor|todesktop|jetbrains|sublime|zed|android\.studio"#,
    #"systempreferences|systemsettings|keychain|passwords|1password|agilebits|bitwarden|lastpass|dashlane|keepass|strongbox|enpass|authy|authenticator|yubi|okta|proton.?pass|nordpass|keepersecurity|keeper password|roboform|macpass|elpass"#,
    #"installer|diskutility|activitymonitor|console$|migration|bootcamp|directoryutility|securityagent|screensharing|teamviewer|anydesk|remotedesktop|rdc|vnc|parallels|vmware|utm"#,
    #"safari|chrome|chromium|firefox|mozilla|edgemac|brave|opera|vivaldi|thebrowser|arc$|duckduckgo|torbrowser|orion|zen.?browser|librewolf|waterfox|mullvad.?browser"#,
    #"wallet|ledger|trezor|metamask|electrum|exodus|coinbase|binance|kraken|bitcoin|monero|stocks|robinhood|tradingview|quicken|moneydance|banktivity"#]
let never = try! NSRegularExpression(pattern: NEVER.joined(separator: "|"), options: .caseInsensitive)
func barred(_ bundle: String, _ name: String, _ at: URL?) -> Bool {
    let hit = { (t: String) in never.firstMatch(in: t, range: NSRange(t.startIndex..., in: t)) != nil }
    if bundle.isEmpty || hit(bundle) || hit(name) { return true }
    guard let says = at.flatMap({ NSDictionary(contentsOf: $0.appendingPathComponent("Contents/Info.plist")) }) else { return false }
    let of = { (key: String, parts: [String]) in (says[key] as? [[String: Any]] ?? []).flatMap { d in parts.flatMap { d[$0] as? [String] ?? [] } }.map { $0.lowercased() } }
    return (says["LSApplicationCategoryType"] as? String ?? "").contains("finance") || of("CFBundleURLTypes", ["CFBundleURLSchemes"]).contains("https")
        && !Set(of("CFBundleDocumentTypes", ["LSItemContentTypes", "CFBundleTypeExtensions", "CFBundleTypeMIMETypes"])).isDisjoint(with: ["public.html", "public.xhtml", "html", "xhtml", "htm", "xhtm", "text/html"])
}

// ---- accessibility
func get(_ e: AXUIElement, _ name: String) -> AnyObject? { var v: AnyObject?; return AXUIElementCopyAttributeValue(e, name as CFString, &v) == .success ? v : nil }
func text(_ e: AXUIElement, _ name: String) -> String { squash(get(e, name) as? String ?? "") }
func squash(_ t: String, _ n: Int = 200) -> String { String(t.split(whereSeparator: \.isWhitespace).joined(separator: " ").prefix(n)) }
func list(_ e: AXUIElement, _ name: String) -> [AXUIElement] { get(e, name) as? [AXUIElement] ?? [] }
func element(_ v: AnyObject?) -> AXUIElement? { v != nil && CFGetTypeID(v) == AXUIElementGetTypeID() ? (v as! AXUIElement) : nil }
func actions(_ e: AXUIElement) -> [String] { var v: CFArray?; return AXUIElementCopyActionNames(e, &v) == .success ? v as? [String] ?? [] : [] }
func settable(_ e: AXUIElement, _ name: String) -> Bool { var b: DarwinBoolean = false; return AXUIElementIsAttributeSettable(e, name as CFString, &b) == .success && b.boolValue }

let KINDS = ["AXButton": "button", "AXMenuButton": "button", "AXPopUpButton": "list", "AXComboBox": "text field", "AXTextField": "text field", "AXTextArea": "text field", "AXSearchField": "text field", "AXCheckBox": "tick box", "AXRadioButton": "tick box", "AXSwitch": "tick box", "AXLink": "link", "AXDisclosureTriangle": "button", "AXMenuItem": "menu item", "AXRow": "row", "AXCell": "row", "AXSlider": "slider", "AXIncrementor": "stepper", "AXScrollArea": "scroll area"]
var refs: [Int: AXUIElement] = [:], count = 0
func label(_ e: AXUIElement) -> String {
    for n in ["AXTitle", "AXDescription"] { let t = text(e, n); if !t.isEmpty { return t } }
    if let l = element(get(e, "AXTitleUIElement")) { let t = text(l, "AXValue"); if !t.isEmpty { return t } }
    for n in ["AXPlaceholderValue", "AXHelp"] { let t = text(e, n); if !t.isEmpty { return t } }
    // Many apps put the words of a button inside it.
    if ["AXButton", "AXLink", "AXMenuButton", "AXCheckBox", "AXRadioButton"].contains(text(e, "AXRole")) { return squash(words(e, 2)) }
    return ""
}
func frame(_ e: AXUIElement) -> CGRect? {
    guard let a = get(e, "AXPosition"), let b = get(e, "AXSize"), CFGetTypeID(a) == AXValueGetTypeID(), CFGetTypeID(b) == AXValueGetTypeID() else { return nil }
    var o = CGPoint.zero, s = CGSize.zero
    return AXValueGetValue(a as! AXValue, .cgPoint, &o) && AXValueGetValue(b as! AXValue, .cgSize, &s) ? CGRect(origin: o, size: s) : nil
}
/// What can be said about a control that has no name: what is in it, what its maker called it, and where it is in the window.
func hint(_ e: AXUIElement) -> String {
    var out: [String] = []
    for c in list(e, "AXChildren").prefix(6) { let t = label(c); if !t.isEmpty { out.append(t); break } }
    let id = text(e, "AXIdentifier"); if !id.isEmpty && !id.hasPrefix("_NS:") { out.append("its maker calls it " + squash(id, 60)) }
    let role = text(e, "AXRoleDescription"); if !text(e, "AXSubrole").isEmpty && !role.isEmpty { out.append(role) }
    if let f = frame(e), let w = element(get(e, "AXWindow")), let g = frame(w), g.width > 1, g.height > 1 {
        let x = (f.midX - g.minX) / g.width, y = (f.midY - g.minY) / g.height
        out.append("at " + (y < 0.34 ? "the top" : y > 0.66 ? "the bottom" : "mid height") + (x < 0.34 ? " left" : x > 0.66 ? " right" : " centre"))
    }
    return out.joined(separator: ", ")
}
// ---- private fields, by their names and by the look of what stands in them
/// The words of a name with one blank around each. labels.py and page.js do the same (tests/test_control.py compares them).
func part(_ t: String) -> String {
    var out = String.UnicodeScalarView()
    for c in t.unicodeScalars {
        switch c.properties.generalCategory {
        case .uppercaseLetter, .lowercaseLetter, .titlecaseLetter, .modifierLetter, .otherLetter, .decimalNumber, .letterNumber, .otherNumber, .nonspacingMark, .spacingMark, .enclosingMark: out.append(c)
        case .format: break
        default: out.append(" ")
        }
    }
    return String(out)
}
let MARKS: [ClosedRange<UInt32>] = [0x300...0x36F, 0x591...0x5C7, 0x64B...0x65F, 0x670...0x670], SAME: [Unicode.Scalar: String] = ["ł": "l", "ø": "o", "đ": "d", "ı": "i", "ß": "ss", "æ": "ae", "œ": "oe", "ς": "σ"]
func wordsOf(_ t: String) -> String {
    let apart = part(t).replacingOccurrences(of: "(?<=[a-z])(?=[A-Z])", with: " ", options: .regularExpression).decomposedStringWithCompatibilityMapping
    let bare = String(String.UnicodeScalarView(apart.unicodeScalars.filter { c in !MARKS.contains { $0.contains(c.value) } })).precomposedStringWithCanonicalMapping.lowercased()
    let low = bare.replacingOccurrences(of: "i\u{307}", with: "i", options: .literal).unicodeScalars.map { SAME[$0] ?? String($0) }.joined()
    return " " + part(low).unicodeScalars.split(separator: " ").map { String(String.UnicodeScalarView($0)) }.joined(separator: " ") + " "
}
/// The number of a payment card or bank account.
func looksPrivate(_ v: String) -> Bool {
    let t = v.replacingOccurrences(of: #"[\s.-]"#, with: "", options: .regularExpression), c = Array(t.utf8); func fits(_ p: String) -> Bool { t.range(of: "^(?:\(p))$", options: .regularExpression) != nil }
    if fits("4[0-9]{15}(?:[0-9]{3})?|5[1-5][0-9]{14}|2[2-7][0-9]{14}|3[47][0-9]{13}|3(?:0[0-5]|[689][0-9])[0-9]{11}|35[0-9]{14}|6[0-9]{15}(?:[0-9]{3})?") {
        return Set(c).count > 1 && c.reversed().enumerated().reduce(0) { let d = (Int($1.element) - 48) * (1 + $1.offset % 2); return $0 + (d > 9 ? d - 9 : d) } % 10 == 0
    }
    return fits("[A-Za-z]{2}[0-9]{2}[A-Za-z0-9]{11,30}") && (c[4...] + c[..<4]).reduce(0) { let n = Int(String(UnicodeScalar($1)), radix: 36) ?? 0; return ($0 * (n > 9 ? 100 : 10) + n) % 97 } == 1
}
// Words for them in many languages come from DENBOX with each request. These here count in any case.
let NAMES = try! NSRegularExpression(pattern: "password|passcode|passphrase| pin | cvv| cvc| iban|card num|card no|cardnumber|security code|verification code|one time| otp |seed phrase|recovery phrase|private key|api ?key|secret")
var secrets = "", hush: NSRegularExpression?
func named(_ t: String) -> Bool { let w = wordsOf(t), all = NSRange(w.startIndex..., in: w); return NAMES.firstMatch(in: w, range: all) != nil || hush?.firstMatch(in: w, range: all) != nil }
func hidden(_ e: AXUIElement, _ label: String) -> Bool {
    let id = text(e, "AXIdentifier")
    return named(label) || named(text(e, "AXPlaceholderValue")) || id.lowercased() != "code" && named(id) || looksPrivate(get(e, "AXValue") as? String ?? "")
}
func bar(_ e: AXUIElement, _ across: Bool) -> AXUIElement? { let b = element(get(e, across ? "AXHorizontalScrollBar" : "AXVerticalScrollBar")); return b != nil && get(b!, "AXValue") is NSNumber && (get(b!, "AXEnabled") as? Bool) != false ? b : nil }
func share(_ b: AXUIElement?) -> Double? { (b.flatMap { get($0, "AXValue") } as? NSNumber)?.doubleValue }
func describe(_ e: AXUIElement) -> [String: Any] {
    let role = text(e, "AXRole"), sub = text(e, "AXSubrole"); var d: [String: Any] = ["kind": KINDS[role] ?? "", "label": label(e)]
    if role == "AXRow" || role == "AXCell" { d["label"] = squash(words(e, 0)) }
    let secret = sub == "AXSecureTextField" || role == "AXSecureTextField" || d["kind"] as? String == "text field" && hidden(e, d["label"] as? String ?? "")
    d["secret"] = secret
    if !secret, let v = get(e, "AXValue") { d["value"] = (v as? String).map { squash($0, 20000) } ?? (v as? NSNumber).map { d["kind"] as? String == "tick box" ? ($0.boolValue ? "on" : "off") : $0.stringValue } ?? "" }
    if role == "AXScrollArea" { d["value"] = ([share(bar(e, false)).map { "\(Int($0 * 100))% down" }, share(bar(e, true)).map { "\(Int($0 * 100))% across" }].compactMap { $0 }).joined(separator: ", ") }
    if let w = element(get(e, "AXWindow")) { d["window"] = text(w, "AXTitle") }
    if (d["label"] as! String).isEmpty && role != "AXScrollArea" { d["hint"] = hint(e) }
    d["enabled"] = (get(e, "AXEnabled") as? Bool) ?? true
    return d
}
/// Typing replaces all that stands in a field. So this says when there is more in it than is read, or something else than plain text of one look.
let MOST = 4000
func limits(_ e: AXUIElement) -> [String: Any] {
    guard let t = get(e, "AXValue") as? String, !t.isEmpty else { return [:] }
    var d: [String: Any] = t.count > MOST ? ["long": true] : [:]
    if t.contains("\u{FFFC}") { d["rich"] = true; return d }   // the sign that stands for a picture or file
    var all = CFRange(location: 0, length: min(20000, (get(e, "AXNumberOfCharacters") as? Int) ?? t.utf16.count)), v: AnyObject?
    guard let r = AXValueCreate(.cfRange, &all), AXUIElementCopyParameterizedAttributeValue(e, "AXAttributedStringForRange" as CFString, r, &v) == .success, let s = v as? NSAttributedString else {
        if text(e, "AXRole") == "AXTextArea" { d["unsure"] = true }; return d
    }
    var looks = Set<String>(), families = Set<String>()
    s.enumerateAttributes(in: NSRange(location: 0, length: s.length)) { a, range, _ in
        let a = Dictionary(uniqueKeysWithValues: a.map { ($0.key.rawValue, $0.value) }), part = (s.string as NSString).substring(with: range), font = a["AXFont"] as? [String: Any] ?? [:], name = font["AXFontName"] as? String ?? ""
        if ["AXLink", "AXAttachment", "AXListItemPrefix"].contains(where: { a[$0] != nil }) { d["rich"] = true }
        guard part.contains(where: { !$0.isWhitespace }) else { return }
        // Another font for signs that the first one does not have, such as emoji, is no formatting.
        if part.unicodeScalars.contains(where: { $0.value < 0x250 && $0.properties.isAlphabetic }) { families.insert(font["AXFontFamily"] as? String ?? "") }
        looks.insert(["\(font["AXFontSize"] ?? "")", "\(name.range(of: "bold|heavy|black", options: [.regularExpression, .caseInsensitive]) != nil)", "\(name.range(of: "italic|oblique", options: [.regularExpression, .caseInsensitive]) != nil)"]
            .joined(separator: " ") + ["AXForegroundColor", "AXBackgroundColor", "AXUnderline", "AXStrikethrough", "AXSuperscript"].map { k in a[k].map { " \(k) \($0)" } ?? "" }.joined())
    }
    if looks.count > 1 || families.count > 1 { d["rich"] = true }
    return d
}
/// What the window itself says about pressing it: that a row cannot just be chosen, where a link leads.
let PRESSES = ["AXPress", "AXPick", "AXConfirm", "AXOpen"]
func nature(_ e: AXUIElement) -> [String: Any] {
    let role = text(e, "AXRole"); var d: [String: Any] = [:]
    // A control that the app shows but gives no way to press: a person would click it, and so does DENBOX, and the owner is told.
    if let k = KINDS[role], !["scroll area", "slider", "stepper", "text field"].contains(k), !(k == "row" && settable(e, "AXSelected")), !PRESSES.contains(where: actions(e).contains) { d["by"] = "mouse" }
    if KINDS[role] == "row" && !settable(e, "AXSelected") { d["acts"] = true }
    if role == "AXLink" { let u = get(e, "AXURL"); d["to"] = squash((u as? URL)?.absoluteString ?? u as? String ?? "", 2000) }
    return d
}
func words(_ e: AXUIElement, _ depth: Int) -> String {
    if depth > 5 { return "" }
    let own = text(e, "AXRole") == "AXStaticText" || text(e, "AXRole") == "AXTextField" && text(e, "AXSubrole") != "AXSecureTextField" ? text(e, "AXValue") : ""
    return ([own] + list(e, "AXChildren").prefix(20).map { words($0, depth + 1) }).filter { !$0.isEmpty }.joined(separator: " ")
}
func held(_ t: String) -> String { " = \"\(t.prefix(MOST))\"" + (t.count > MOST ? ", cut here: the field holds \(t.count - MOST) more characters" : "") }
func read(_ pid: pid_t) -> [String: Any] {
    let app = AXUIElementCreateApplication(pid); AXUIElementSetMessagingTimeout(app, 2)
    refs = [:]; spots = [:]; var out: [String] = [], seen = 0; let end = Date().addingTimeInterval(8); var cut = false
    func mark(_ e: AXUIElement) -> Int { count += 1; refs[count] = e; return count }
    func walk(_ e: AXUIElement, _ depth: Int) {
        seen += 1; if seen > 4000 || depth > 60 || Date() > end { cut = true; return }
        let role = text(e, "AXRole"); if role == "AXMenuBar" || (get(e, "AXHidden") as? Bool) == true { return }
        if role == "AXStaticText" || role == "AXHeading" { let t = text(e, "AXValue"); let s = t.isEmpty ? label(e) : t; if !s.isEmpty { out.append(s) }; return }
        if role == "AXImage" { let t = label(e); if !t.isEmpty { out.append("[picture: \(t)]") }; return }
        if role == "AXScrollArea" { if bar(e, false) != nil || bar(e, true) != nil { let d = describe(e); out.append("[\(mark(e)) scroll area \"\(d["label"] as! String)\", \(d["value"] as! String)]") } }
        else if let kind = KINDS[role], role != "AXCell" {
            let d = describe(e), name = d["label"] as! String, value = d["value"] as? String ?? ""
            if !(name.isEmpty && role == "AXRow") {
                out.append("[\(mark(e)) \(kind) \"\(name)\"" + (d["secret"] as! Bool ? ", private: only the owner fills it" : kind == "text field" ? held(get(e, "AXValue") as? String ?? "") : value.isEmpty || kind == "row" ? "" : " = \(value)") + ((d["hint"] as? String).map { $0.isEmpty ? "" : ", no name: \($0)" } ?? "") + (d["enabled"] as! Bool ? "" : ", switched off") + "]")
            }
            if !["AXRow", "AXComboBox"].contains(role) { return }
            if role == "AXRow" { for c in list(e, "AXChildren") { for x in [c] + list(c, "AXChildren") where ["AXButton", "AXCheckBox", "AXPopUpButton"].contains(text(x, "AXRole")) { walk(x, depth + 1) } }; return }
        }
        // Long tables: only what is on screen.
        let rows = list(e, "AXVisibleRows"), kids = rows.isEmpty ? list(e, "AXChildren") : rows
        for c in kids { walk(c, depth + 1) }
    }
    let windows = list(app, "AXWindows")
    for w in windows { out.append("## Window: \(text(w, "AXTitle"))" + ((get(w, "AXMinimized") as? Bool) == true ? " (minimised)" : "")); for c in list(w, "AXChildren") { walk(c, 0) } }
    return ["text": out.joined(separator: "\n"), "windows": windows.count, "cut": cut]
}
// ---- the picture of the window, for what Accessibility does not show
struct Aim { var x: Double, y: Double, window: CGWindowID, size: CGSize, around: [UInt8], thing: AXUIElement?, look: [String: Any] }
var spots: [Int: (String, CGRect)] = [:], aimed: Aim?
/// Waits for an async call. Only the work queue does this, never the main thread.
func wait<T>(_ f: @escaping () async -> T?) -> T? { let s = DispatchSemaphore(value: 0); var v: T?; Task.detached { v = await f(); s.signal() }; return s.wait(timeout: .now() + 10) == .success ? v : nil }
/// The front window of the app, wherever it is and on whichever display, with its frame in global points.
func picture(_ pid: pid_t) -> (CGImage, CGRect, CGWindowID, String)? {
    guard CGPreflightScreenCaptureAccess() else { return nil }
    let front = element(get(AXUIElementCreateApplication(pid), "AXFocusedWindow")).flatMap(frame)
    return wait {
        guard let all = try? await SCShareableContent.excludingDesktopWindows(true, onScreenWindowsOnly: false) else { return nil }
        func rank(_ w: SCWindow) -> Double { (w.isOnScreen ? 1e9 : 0) + (front.map { abs($0.minX - w.frame.minX) + abs($0.minY - w.frame.minY) + abs($0.width - w.frame.width) + abs($0.height - w.frame.height) < 4 } == true ? 1e8 : 0) + w.frame.width * w.frame.height }
        guard let w = all.windows.filter({ $0.owningApplication?.processID == pid && $0.windowLayer == 0 && $0.frame.width > 80 }).max(by: { rank($0) < rank($1) }) else { return nil }
        let f = SCContentFilter(desktopIndependentWindow: w), c = SCStreamConfiguration(), k = min(Double(f.pointPixelScale), 3200 / max(w.frame.width, w.frame.height))
        c.width = Int(w.frame.width * k); c.height = Int(w.frame.height * k); c.showsCursor = false; c.ignoreShadowsSingleWindow = true
        guard let i = try? await SCScreenshotManager.captureImage(contentFilter: f, configuration: c) else { return nil }
        return (i, w.frame, w.windowID, w.title ?? "")
    }
}
func save(_ i: CGImage, _ path: String) -> Bool { NSBitmapImageRep(cgImage: i).representation(using: .png, properties: [:]).flatMap { try? $0.write(to: URL(fileURLWithPath: path)) } != nil }
/// A small grey version, to tell whether something looks the same as before.
func small(_ i: CGImage, _ n: Int = 24) -> [UInt8] {
    var b = [UInt8](repeating: 0, count: n * n)
    b.withUnsafeMutableBytes { p in let c = CGContext(data: p.baseAddress, width: n, height: n, bitsPerComponent: 8, bytesPerRow: n, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue); c?.interpolationQuality = .medium; c?.draw(i, in: CGRect(x: 0, y: 0, width: n, height: n)) }
    return b
}
func unlike(_ a: [UInt8], _ b: [UInt8]) -> Int { a.count == b.count ? zip(a, b).map { abs(Int($0) - Int($1)) }.max() ?? 0 : 255 }
func crop(_ i: CGImage, _ x: Double, _ y: Double, _ frame: CGRect, _ w: Double, _ h: Double) -> CGImage? {
    let k = Double(i.width) / frame.width, r = CGRect(x: x * Double(i.width) - w * k / 2, y: y * Double(i.height) - h * k / 2, width: w * k, height: h * k)
    return i.cropping(to: r.intersection(CGRect(x: 0, y: 0, width: i.width, height: i.height)))
}
/// The surroundings of a place with a ring around it, to show to the owner.
func shown(_ i: CGImage, _ x: Double, _ y: Double, _ frame: CGRect) -> CGImage? {
    let k = Double(i.width) / frame.width
    guard let c = CGContext(data: nil, width: i.width, height: i.height, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { return nil }
    c.draw(i, in: CGRect(x: 0, y: 0, width: i.width, height: i.height)); let at = CGPoint(x: x * Double(i.width), y: (1 - y) * Double(i.height))
    for (r, w, col) in [(17.0, 6.0, CGColor(gray: 1, alpha: 1)), (17.0, 3.0, CGColor(red: 0.85, green: 0.1, blue: 0.1, alpha: 1))] { c.setStrokeColor(col); c.setLineWidth(w * k); c.strokeEllipse(in: CGRect(x: at.x - r * k, y: at.y - r * k, width: 2 * r * k, height: 2 * r * k)) }
    return c.makeImage().flatMap { crop($0, x, y, frame, 320, 180) }
}
func recognise(_ i: CGImage) -> [(String, CGRect)] {
    let r = VNRecognizeTextRequest(); r.recognitionLevel = .accurate; r.usesLanguageCorrection = false; r.automaticallyDetectsLanguage = true
    try? VNImageRequestHandler(cgImage: i).perform([r])
    return (r.results ?? []).compactMap { o in o.topCandidates(1).first.map { (squash($0.string), CGRect(x: o.boundingBox.minX, y: 1 - o.boundingBox.maxY, width: o.boundingBox.width, height: o.boundingBox.height)) } }.sorted { ($0.1.midY, $0.1.midX) < ($1.1.midY, $1.1.midX) }
}
/// The control that macOS knows at a point of this app, if any, looking a few levels up for one that can be pressed.
func under(_ pid: pid_t, _ p: CGPoint) -> (AXUIElement?, Bool) {
    var v: AXUIElement?; let app = AXUIElementCreateApplication(pid); AXUIElementSetMessagingTimeout(app, 2)
    guard AXUIElementCopyElementAtPosition(app, Float(p.x), Float(p.y), &v) == .success, let hit = v else { return (nil, false) }
    var owner: pid_t = 0; AXUIElementGetPid(hit, &owner); if owner != pid { return (nil, false) }
    var e = hit, secret = false
    for _ in 0..<5 { if text(e, "AXSubrole") == "AXSecureTextField" { secret = true }; if KINDS[text(e, "AXRole")] != nil && text(e, "AXRole") != "AXScrollArea" { return (e, secret) }; guard let up = element(get(e, "AXParent")) else { break }; e = up }
    return (nil, secret)
}

func alike(_ a: AXUIElement?, _ b: AXUIElement?) -> Bool { a == nil && b == nil || a != nil && b != nil && CFEqual(a!, b!) }
/// True if the control belongs to another window of the app than the one in the picture, such as a panel floating above it.
func elsewhere(_ e: AXUIElement?, _ f: CGRect) -> Bool {
    guard let e, let w = element(get(e, "AXWindow")), let g = frame(w) else { return false }
    return abs(g.minX - f.minX) + abs(g.minY - f.minY) + abs(g.width - f.width) + abs(g.height - f.height) > 8
}
/// Where a key would go right now: window, field, and the button that Return presses.
/// The app the owner was in. It comes back as soon as a click or keys that need the other app in front are done.
var before: NSRunningApplication?
func isAhead(_ pid: pid_t) -> Bool { (get(AXUIElementCreateApplication(pid), "AXFrontmost") as? Bool) == true }
/// Brings the app to the front for a moment. Returns why not, or nothing. While somebody types or moves something with the mouse nothing is taken from them.
func ahead(_ pid: pid_t) -> [String: Any]? {
    if isAhead(pid) { return nil }
    let kinds: [CGEventType] = [.leftMouseDown, .rightMouseDown, .otherMouseDown, .leftMouseDragged, .scrollWheel, .keyDown]
    if kinds.map({ CGEventSource.secondsSinceLastEventType(.hidSystemState, eventType: $0) }).min() ?? 99 < 1.5 { return ["inuse": true] }
    if before == nil { before = NSWorkspace.shared.frontmostApplication }
    AXUIElementSetAttributeValue(AXUIElementCreateApplication(pid), "AXFrontmost" as CFString, kCFBooleanTrue); var n = 0
    while !isAhead(pid) && n < 30 { Thread.sleep(forTimeInterval: 0.05); n += 1 }
    Thread.sleep(forTimeInterval: 0.25); return isAhead(pid) ? nil : ["behind": true]
}
/// Gives the front back, unless the owner went somewhere else by themself, or a menu is open that would close.
func back(_ pid: pid_t, _ last: Bool = false) {
    guard let b = before else { return }
    let ax = AXUIElementCreateApplication(pid), at = element(get(ax, "AXFocusedUIElement")).map { text($0, "AXRole") } ?? ""
    if !last && (at.hasPrefix("AXMenu") || list(ax, "AXChildren").contains { text($0, "AXRole") == "AXMenu" }) { return }
    before = nil; if !b.isTerminated, b.processIdentifier != pid, last || isAhead(pid) { AXUIElementSetAttributeValue(AXUIElementCreateApplication(b.processIdentifier), "AXFrontmost" as CFString, kCFBooleanTrue) }
}
/// One click in a window of this app, at a place from its top left. The pointer on the screen stays where it is.
func knock(_ pid: pid_t, _ id: CGWindowID, _ x: Double, _ y: Double, right: Bool = false, times: Int = 1, to: CGPoint? = nil) -> Bool {
    // macOS carries the place in the window from its top left. NSEvent reaches that by flipping with the height of the main display
    // (measured: tests/reach.py with the window in different places), so the height goes in here and cancels out.
    let high = CGDisplayBounds(CGMainDisplayID()).height; var all: [CGEvent] = []
    func add(_ kind: NSEvent.EventType, _ p: CGPoint, _ n: Int, _ force: Float) -> Bool {
        guard let m = NSEvent.mouseEvent(with: kind, location: NSPoint(x: p.x, y: high - p.y), modifierFlags: [], timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: Int(id), context: nil, eventNumber: Int(x * 10), clickCount: n, pressure: force)?.cgEvent else { return false }
        m.setIntegerValueField(.mouseEventWindowUnderMousePointer, value: Int64(id)); m.setIntegerValueField(.mouseEventWindowUnderMousePointerThatCanHandleThisEvent, value: Int64(id)); all.append(m); return true
    }
    let from = CGPoint(x: x, y: y)
    for n in 1...times {
        guard add(right ? .rightMouseDown : .leftMouseDown, from, n, 1) else { return false }
        if let to { for k in 1...12 { let part = Double(k) / 12; guard add(.leftMouseDragged, CGPoint(x: x + (to.x - x) * part, y: y + (to.y - y) * part), 1, 1) else { return false } } }
        guard add(right ? .rightMouseUp : .leftMouseUp, to ?? from, n, 0) else { return false }
    }
    // A button that went down always comes up again, also when Stop comes in between: the rest is one short burst.
    hands.lock(); defer { hands.unlock() }
    for m in all { m.postToPid(pid); Thread.sleep(forTimeInterval: to == nil ? 0.05 : 0.02) }
    return true
}
/// The window of the app with this place on the screen. Needs no picture of it.
func number(_ pid: pid_t, _ f: CGRect) -> CGWindowID? {
    let all = CGWindowListCopyWindowInfo([.optionAll, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
    let mine = all.filter { w in
        guard w[kCGWindowOwnerPID as String] as? Int == Int(pid), let b = w[kCGWindowBounds as String] as? NSDictionary, let r = CGRect(dictionaryRepresentation: b) else { return false }
        return abs(r.minX - f.minX) + abs(r.minY - f.minY) + abs(r.width - f.width) + abs(r.height - f.height) < 4
    }
    // From front to back. What is on top at the place of the click was asked before, and it was this control: so of two full-size windows in one place it is in the first.
    let w = mine.first { ($0[kCGWindowIsOnscreen as String] as? Bool) == true } ?? (mine.count == 1 ? mine[0] : nil)
    return (w?[kCGWindowNumber as String] as? Int).map { CGWindowID($0) }
}
/// Clicks the middle of a control that has no way to be pressed. Returns why not, or nothing when the click was sent.
/// Whether what is at a place is this control, or the text or cell of this row. Another control inside the row, such as a button, is not.
func isPart(_ hit: AXUIElement?, _ e: AXUIElement) -> Bool {
    if alike(hit, e) { return true }
    guard var at = hit, KINDS[text(e, "AXRole")] == "row", ["row", "text field"].contains(KINDS[text(at, "AXRole")] ?? "") else { return false }
    for _ in 0..<5 { guard let up = element(get(at, "AXParent")) else { return false }; if CFEqual(up, e) { return true }; at = up }
    return false
}
/// The part of a control that can be seen: inside its window and every area it scrolls in. One that is out of sight is brought into view first, if the app can do that.
func visible(_ e: AXUIElement, _ f: CGRect, _ bring: Bool = true) -> CGRect? {
    var r = frame(e)?.intersection(f) ?? .null, at = e
    for _ in 0..<12 { guard !r.isNull, let up = element(get(at, "AXParent")) else { break }; at = up; if text(up, "AXRole") == "AXScrollArea", let s = frame(up) { r = r.intersection(s) } }
    if !r.isNull && r.width > 2 && r.height > 2 && r.height >= min(12, (frame(e)?.height ?? 0) * 0.6) { return r }
    if !bring { return nil }
    if actions(e).contains("AXScrollToVisible") { AXUIElementPerformAction(e, "AXScrollToVisible" as CFString); Thread.sleep(forTimeInterval: 0.3); if let r = visible(e, f, false) { return r } }
    at = e   // by the scroll bar, so that it comes to the middle
    for _ in 0..<12 {
        guard let up = element(get(at, "AXParent")) else { return nil }
        if text(up, "AXRole") == "AXScrollArea", let b = bar(up, false), settable(b, "AXValue"), let s = frame(up), let all = frame(at), let r = frame(e), all.height > s.height + 1 {
            AXUIElementSetAttributeValue(b, "AXValue" as CFString, NSNumber(value: Double(min(1, max(0, (r.midY - all.minY - s.height / 2) / (all.height - s.height)))))); Thread.sleep(forTimeInterval: 0.3); return visible(e, f, false)
        }
        at = up
    }
    return nil
}
func click(_ pid: pid_t, _ e: AXUIElement, _ was: [String: Any], _ look: () -> [String: Any], right: Bool = false, times: Int = 1, to: AXUIElement? = nil) -> [String: Any]? {
    if let no = ahead(pid) { return no }
    guard let w = element(get(e, "AXWindow")), let f = frame(w), let r = visible(e, f) else { return ["unseen": true] }
    let p = CGPoint(x: r.midX, y: r.midY), (hit, secret) = under(pid, p); if secret { return ["secret": true] }
    guard isPart(hit, e) else { return ["covered": true] }
    // Coming to the front can change what is there.
    guard same(look(), was) else { return ["changed": true] }
    guard let id = number(pid, f) else { return ["covered": true] }
    var end: CGPoint? = nil
    if let to {
        guard let w2 = element(get(to, "AXWindow")), alike(w, w2), let t = visible(to, f, false) else { return ["unseen": true] }
        let q = CGPoint(x: t.midX, y: t.midY), (there, private_) = under(pid, q); if private_ { return ["secret": true] }
        guard isPart(there, to) else { return ["covered": true] }
        end = CGPoint(x: q.x - f.minX, y: q.y - f.minY)
    }
    if ended() { return ["stopped": true] }
    return knock(pid, id, p.x - f.minX, p.y - f.minY, right: right, times: times, to: end) ? nil : ["ok": false]
}
struct Poise {
    let window: AXUIElement?, focus: AXUIElement?, look: [String: Any]
    init(_ w: AXUIElement?, _ f: AXUIElement?, _ d: [String: Any]) { window = w; focus = f; look = d }
}
var poised: Poise?
func poise(_ pid: pid_t) -> Poise {
    let app = AXUIElementCreateApplication(pid); AXUIElementSetMessagingTimeout(app, 2)
    let w = element(get(app, "AXFocusedWindow")), f = element(get(app, "AXFocusedUIElement")); var d: [String: Any] = ["window": w.map { text($0, "AXTitle") } ?? ""]
    d["sheets"] = w.map { list($0, "AXChildren").filter { text($0, "AXRole") == "AXSheet" }.count } ?? 0
    d["button"] = w.flatMap { element(get($0, "AXDefaultButton")) }.map(label) ?? ""; d["focus"] = f.map(describe) ?? [:]
    return Poise(w, f, d)
}
func menus(_ pid: pid_t, _ path: [String]) -> (AXUIElement?, [String]) {
    let app = AXUIElementCreateApplication(pid); AXUIElementSetMessagingTimeout(app, 2)
    guard var at = element(get(app, "AXMenuBar")) else { return (nil, []) }
    func items(_ e: AXUIElement) -> [AXUIElement] { let k = list(e, "AXChildren"); return k.count == 1 && text(k[0], "AXRole") == "AXMenu" ? list(k[0], "AXChildren") : k }
    for p in path { guard let n = items(at).first(where: { text($0, "AXTitle").lowercased().trimmingCharacters(in: CharacterSet(charactersIn: "….")) == p.lowercased().trimmingCharacters(in: CharacterSet(charactersIn: " ….")) }) else { return (nil, items(at).map { text($0, "AXTitle") }.filter { !$0.isEmpty }) }; at = n }
    return (at, items(at).map { let t = text($0, "AXTitle"); return t.isEmpty ? "" : t + ((get($0, "AXEnabled") as? Bool) == false ? " (switched off)" : "") }.filter { !$0.isEmpty })
}
/// "command+shift+n" as (what the key writes or its number, modifiers). nil: not one key with modifiers.
func chord(_ t: String) -> (String, CGEventFlags)? {
    let parts = t.lowercased().components(separatedBy: "+").map { $0.trimmingCharacters(in: .whitespaces) }; guard let key = parts.last, key.count == 1 || KEYS[key] != nil else { return nil }
    var f: CGEventFlags = []; for p in parts.dropLast() { guard let m = ["command": CGEventFlags.maskCommand, "shift": .maskShift, "option": .maskAlternate, "control": .maskControl][p], !f.contains(m) else { return nil }; f.insert(m) }
    return (key, f)
}
/// The menu item that this shortcut stands for in this app, as its path. An item can be chosen without the app in front, and the owner reads its name instead of a key.
func meant(_ pid: pid_t, _ key: String, _ f: CGEventFlags) -> [String]? {
    let app = AXUIElementCreateApplication(pid); AXUIElementSetMessagingTimeout(app, 2); guard let bar = element(get(app, "AXMenuBar")) else { return nil }
    let want = (f.contains(.maskShift) ? 1 : 0) | (f.contains(.maskAlternate) ? 2 : 0) | (f.contains(.maskControl) ? 4 : 0) | (f.contains(.maskCommand) ? 0 : 8), end = Date().addingTimeInterval(4)
    func look(_ e: AXUIElement, _ path: [String]) -> [String]? {
        for i in list(e, "AXChildren") where Date() < end {
            if text(i, "AXRole") == "AXMenu" { if let p = look(i, path) { return p }; continue }
            let at = path + [text(i, "AXTitle")], c = text(i, "AXMenuItemCmdChar").lowercased(), v = (get(i, "AXMenuItemCmdVirtualKey") as? NSNumber)?.intValue
            if (!c.isEmpty && c == key || v != nil && v == KEYS[key]) && (get(i, "AXMenuItemCmdModifiers") as? NSNumber)?.intValue == want { return at }
            if path.count < 4, let p = look(i, at) { return p }
        }
        return nil
    }
    for top in list(bar, "AXChildren").dropFirst() { if let p = look(top, [text(top, "AXTitle")]) { return p } }   // the first one is the Apple menu
    return nil
}
/// Every item of the menus that can be chosen now, as its path. The first menu, the Apple menu, is left out.
func paths(_ pid: pid_t) -> [[String]] {
    let app = AXUIElementCreateApplication(pid); AXUIElementSetMessagingTimeout(app, 2); var out: [[String]] = []; let end = Date().addingTimeInterval(5)
    func walk(_ e: AXUIElement, _ path: [String]) {
        for i in list(e, "AXChildren") where Date() < end && out.count < 400 {
            let t = text(i, "AXTitle"); if t.isEmpty || (get(i, "AXEnabled") as? Bool) == false { continue }
            let below = path.count < 3 ? list(i, "AXChildren").filter { text($0, "AXRole") == "AXMenu" } : []
            if let m = below.first, !list(m, "AXChildren").isEmpty { walk(m, path + [t]) } else { out.append(path + [t]) }
        }
    }
    if let bar = element(get(app, "AXMenuBar")) { for top in list(bar, "AXChildren").dropFirst() { for m in list(top, "AXChildren") { walk(m, [text(top, "AXTitle")]) } } }
    return out
}
/// The number of the key that writes this letter on the keyboard in use.
func code(_ c: String) -> Int? {
    if let k = KEYS[c] { return k }
    return DispatchQueue.main.sync {
        guard let at = TISCopyCurrentASCIICapableKeyboardLayoutInputSource()?.takeRetainedValue(), let raw = TISGetInputSourceProperty(at, kTISPropertyUnicodeKeyLayoutData) else { return nil }
        return (Unmanaged<CFData>.fromOpaque(raw).takeUnretainedValue() as Data).withUnsafeBytes { p in
            guard let layout = p.bindMemory(to: UCKeyboardLayout.self).baseAddress else { return nil }
            return (0..<128).first { k in var dead: UInt32 = 0, n = 0, u = [UniChar](repeating: 0, count: 4); return UCKeyTranslate(layout, UInt16(k), UInt16(kUCKeyActionDown), 0, UInt32(LMGetKbdType()), OptionBits(kUCKeyTranslateNoDeadKeysMask), &dead, 4, &n, &u) == noErr && String(utf16CodeUnits: u, count: n).lowercased() == c }
        }
    }
}
/// Where the app may hang an open list or menu: on the control, on what it is in (a table, for a row of it), or on the app itself.
func near(_ e: AXUIElement, _ app: AXUIElement) -> [AXUIElement] {
    var out = list(e, "AXChildren"), at = e
    for _ in 0..<8 { guard let up = element(get(at, "AXParent")), text(up, "AXRole") != "AXApplication" else { break }; out += list(up, "AXChildren").filter { text($0, "AXRole") == "AXMenu" }; at = up }
    return out + list(app, "AXChildren")
}
/// Opens the list of a control, or the menu a right click would open, and gives its items. nil: there is none. The app answers a press on a list only when the list is closed again, so nobody waits for that.
func unfold(_ pid: pid_t, _ e: AXUIElement, _ context: Bool) -> [AXUIElement]? {
    let app = AXUIElementCreateApplication(pid)
    func open() -> AXUIElement? { near(e, app).first { text($0, "AXRole") == "AXMenu" && !list($0, "AXChildren").isEmpty } }
    if open() == nil {
        guard let a = (context ? ["AXShowMenu"] : ["AXPress", "AXShowMenu"]).first(where: actions(e).contains) else { return nil }
        AXUIElementSetMessagingTimeout(e, 0.4); AXUIElementPerformAction(e, a as CFString); AXUIElementSetMessagingTimeout(e, 2)
    }
    for _ in 0..<30 { if let m = open() { return list(m, "AXChildren") }; Thread.sleep(forTimeInterval: 0.05) }
    return nil
}
func fold(_ pid: pid_t, _ e: AXUIElement) {
    for m in near(e, AXUIElementCreateApplication(pid)) where text(m, "AXRole") == "AXMenu" { AXUIElementPerformAction(m, "AXCancel" as CFString) }
    Thread.sleep(forTimeInterval: 0.15)
}
func locked() -> Bool { ((CGSessionCopyCurrentDictionary() as? [String: Any])?["CGSSessionScreenIsLocked"] as? Bool) == true }
func same(_ a: [String: Any], _ b: [String: Any]) -> Bool { NSDictionary(dictionary: a).isEqual(to: b) }

// Set by the stop key or button. From then on nothing more is sent to any app by this helper, whatever DENBOX asks.
let guardLock = NSLock(); var halted = false, atWork = false
func stopAll() { guardLock.lock(); if atWork { halted = true }; guardLock.unlock(); emit(["event": "stop"]) }
func ended() -> Bool { guardLock.lock(); defer { guardLock.unlock() }; return halted }
let EFFECTS: Set<String> = ["open", "choose", "key", "press", "fill", "scroll", "adjust", "click", "pick", "double", "context", "drag"]

// ---- the banner that shows while the agent works, and the stop key
final class Banner: NSObject {
    let panel = NSPanel(contentRect: NSRect(x: 0, y: 0, width: 520, height: 44), styleMask: [.nonactivatingPanel, .borderless], backing: .buffered, defer: false), words = NSTextField(labelWithString: "")
    override init() {
        super.init(); panel.level = .statusBar; panel.isFloatingPanel = true; panel.hidesOnDeactivate = false; panel.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]; panel.backgroundColor = .clear; panel.isOpaque = false; panel.hasShadow = true
        let stop = NSButton(title: "Stop Agent", target: self, action: #selector(halt)); stop.bezelStyle = .rounded; stop.bezelColor = .systemRed
        words.textColor = .white; words.font = .systemFont(ofSize: 13, weight: .medium); words.lineBreakMode = .byTruncatingTail; words.setContentCompressionResistancePriority(.init(1), for: .horizontal); words.setContentHuggingPriority(.init(1), for: .horizontal)
        let row = NSStackView(views: [words, stop]); row.edgeInsets = NSEdgeInsets(top: 8, left: 16, bottom: 8, right: 10); row.wantsLayer = true; row.layer?.backgroundColor = NSColor(calibratedRed: 0.13, green: 0.2, blue: 0.42, alpha: 1).cgColor; row.layer?.cornerRadius = 12; panel.contentView = row
    }
    @objc func halt() { stopAll() }
    func show(_ t: String) { words.stringValue = t; words.toolTip = t; if t.isEmpty { return panel.orderOut(nil) }; if let f = (NSScreen.screens.first { $0.frame.contains(NSEvent.mouseLocation) } ?? NSScreen.main)?.visibleFrame { panel.setFrameOrigin(NSPoint(x: f.midX - 260, y: f.maxY - 56)) }; panel.orderFrontRegardless() }
}
let app = NSApplication.shared; app.setActivationPolicy(.accessory); let banner = Banner()
var hot: EventHotKeyRef?, kind = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
InstallEventHandler(GetApplicationEventTarget(), { _, _, _ in stopAll(); return noErr }, 1, &kind, nil, nil)
let hotkey = RegisterEventHotKey(UInt32(kVK_ANSI_Period), UInt32(cmdKey | optionKey | controlKey), EventHotKeyID(signature: 0x444E4258, id: 1), GetApplicationEventTarget(), 0, &hot) == noErr

let KEYS: [String: Int] = ["return": kVK_Return, "escape": kVK_Escape, "tab": kVK_Tab, "space": kVK_Space, "up": kVK_UpArrow, "down": kVK_DownArrow, "left": kVK_LeftArrow, "right": kVK_RightArrow, "page up": kVK_PageUp, "page down": kVK_PageDown, "home": kVK_Home, "end": kVK_End]
var took: pid_t = 0
func take(_ q: [String: Any]) {
    took = 0; defer { if took != 0 { back(took) } }
    if let s = q["secrets"] as? String, s != secrets { secrets = s; hush = s.isEmpty ? nil : try? NSRegularExpression(pattern: s) }
    let id = q["id"] ?? 0, op = q["op"] as? String ?? "", pid = pid_t(q["pid"] as? Int ?? 0), reply = { (v: [String: Any]) in emit(v.merging(["id": id]) { $1 }) }
    func show(_ a: NSRunningApplication) -> [String: Any] { ["name": a.localizedName ?? "", "bundle": a.bundleIdentifier ?? "", "pid": Int(a.processIdentifier), "path": a.bundleURL?.resolvingSymlinksInPath().path ?? ""] }
    if !serves { return reply(["stranger": true]) }
    if EFFECTS.contains(op) && ended() { return reply(["stopped": true]) }
    switch op {
    case "known": return reply(["known": known(q["at"] as? String ?? "", URL(fileURLWithPath: q["here"] as? String ?? "/")), "own": own(), "caller": caller()])   // these two only answer, for the tests
    case "barred": return reply(["barred": barred(q["bundle"] as? String ?? "", q["name"] as? String ?? "", (q["path"] as? String).map { URL(fileURLWithPath: $0) })])
    case "status": return reply(["access": AXIsProcessTrusted(), "screen": CGPreflightScreenCaptureAccess(), "hotkey": hotkey])
    case "ask": if q["what"] as? String == "screen" { CGRequestScreenCaptureAccess() } else { _ = AXIsProcessTrustedWithOptions([kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String: true] as CFDictionary) }; return reply([:])
    case "words": let t = q["value"] as? String ?? ""; return reply(["words": wordsOf(t), "private": looksPrivate(t)])
    case "apps": return reply(["apps": NSWorkspace.shared.runningApplications.filter { $0.activationPolicy == .regular }.map(show)])
    case "busy": if (q["text"] as? String ?? "").isEmpty, let a = NSWorkspace.shared.frontmostApplication, before != nil { back(a.processIdentifier, true) }; guardLock.lock(); atWork = !(q["text"] as? String ?? "").isEmpty; guardLock.unlock(); DispatchQueue.main.async { banner.show(q["text"] as? String ?? ""); reply([:]) }; return
    case "open":
        let at = URL(fileURLWithPath: q["path"] as? String ?? "").resolvingSymlinksInPath(), about = Bundle(url: at)?.infoDictionary ?? [:], c = NSWorkspace.OpenConfiguration(); c.activates = false; c.addsToRecentItems = false
        if [at.deletingPathExtension().lastPathComponent, about["CFBundleName"] as? String ?? "", about["CFBundleDisplayName"] as? String ?? ""].contains(where: { barred(about["CFBundleIdentifier"] as? String ?? "", $0, at) }) { return reply(["barred": true]) }
        NSWorkspace.shared.openApplication(at: at, configuration: c) { a, e in DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { reply(a.map { ["app": show($0)] } ?? ["failed": true]) } }; return
    default: break
    }
    if locked() { return reply(["locked": true]) }
    guard let target = NSRunningApplication(processIdentifier: pid), !target.isTerminated else { return reply(["quit": true]) }
    if barred(target.bundleIdentifier ?? "", target.localizedName ?? "", target.bundleURL) { return reply(["barred": true]) }
    if ["press", "fill", "click", "pick", "double", "context", "drag"].contains(op) { took = pid }
    if op == "shot" { return reply(["ok": picture(pid).map { save($0.0, q["path"] as? String ?? "/dev/null") } ?? false]) }
    guard AXIsProcessTrusted() else { return reply(["noaccess": true]) }
    let want = q["path"] as? [String] ?? []
    switch op {
    case "read": return reply(read(pid))
    case "menu": let (e, items) = menus(pid, want); return reply(["found": e != nil, "items": items])
    case "paths": return reply(["paths": paths(pid)])
    case "meant": return reply(["path": chord(q["key"] as? String ?? "").flatMap { meant(pid, $0.0, $0.1) } ?? []])
    case "choose":
        let (e, items) = menus(pid, want); guard let e, want.count > 1 else { return reply(["found": false, "items": items]) }
        if !items.isEmpty { return reply(["submenu": true, "items": items]) }
        if (get(e, "AXEnabled") as? Bool) == false { return reply(["off": true]) }
        let r = AXUIElementPerformAction(e, kAXPressAction as CFString); Thread.sleep(forTimeInterval: 0.8); return reply(["ok": r == .success || r == .cannotComplete])
    case "focus":
        let p = poise(pid); if (p.look["focus"] as? [String: Any])?["secret"] as? Bool == true { return reply(["secret": true]) }
        poised = p; return reply(["thing": p.look])
    case "key":
        guard let (name, flags) = chord(q["key"] as? String ?? ""), !(name.count == 1 && flags.isDisjoint(with: [.maskCommand, .maskControl])), let code = code(name) else { return reply(["unknown": true]) }   // a letter by itself would be typed: that is for the text of a field
        // Keys go to the focused field, so never into a private one.
        let p = poise(pid); if (p.look["focus"] as? [String: Any])?["secret"] as? Bool == true { return reply(["secret": true]) }
        // A key acts on whatever is in front, so that must still be what it was when the owner was asked.
        guard let was = poised, alike(was.window, p.window), alike(was.focus, p.focus), same(was.look, p.look) else { poised = nil; return reply(["changed": true]) }
        poised = nil; if ended() { return reply(["stopped": true]) }
        for down in [true, false] { let k = CGEvent(keyboardEventSource: nil, virtualKey: CGKeyCode(code), keyDown: down); k?.flags = flags; k?.postToPid(pid) }
        Thread.sleep(forTimeInterval: 0.6); return reply(["ok": true])
    case "seen":
        guard let (i, _, _, title) = picture(pid) else { return reply(["noscreen": true]) }
        spots = [:]; var out: [String] = []
        for (t, box) in recognise(i).prefix(300) where !t.isEmpty { count += 1; spots[count] = (t, box); out.append("[\(count) spot \"\(t)\"] at \(Int(box.midX * 100))% across, \(Int(box.midY * 100))% down") }
        return reply(["text": out.joined(separator: "\n"), "window": title])
    case "aim":
        // Finds out what is at a place, remembers how it looks, and saves a picture of it for the owner. Presses nothing.
        guard let (i, f, id, title) = picture(pid) else { return reply(["noscreen": true]) }
        var x = q["x"] as? Double ?? -1, y = q["y"] as? Double ?? -1, name = ""
        if let r = q["ref"] as? Int {
            guard let (t, box) = spots[r] else { return reply(["gone": true]) }
            guard let now = recognise(i).first(where: { $0.0 == t && abs($0.1.midX - box.midX) < 0.02 && abs($0.1.midY - box.midY) < 0.02 }) else { return reply(["changed": true]) }
            (x, y, name) = (now.1.midX, now.1.midY, t)
        }
        guard x > 0.001, x < 0.999, y > 0.001, y < 0.999, let near = crop(i, x, y, f, 60, 40) else { return reply(["outside": true]) }
        let (e, secret) = under(pid, CGPoint(x: f.minX + x * f.width, y: f.minY + y * f.height)); if secret { return reply(["secret": true]) }
        if elsewhere(e, f) { return reply(["covered": true]) }
        let there = e.map(describe)
        aimed = Aim(x: x, y: y, window: id, size: f.size, around: small(near), thing: e, look: there ?? [:])
        let pic = shown(i, x, y, f).map { save($0, q["path"] as? String ?? "/dev/null") } ?? false
        return reply(["thing": ["kind": "place", "label": name, "under": there?["label"] as? String ?? "", "underkind": there?["kind"] as? String ?? "", "window": title], "picture": pic, "look": small(i).map { String($0 / 32) }.joined()])
    case "click":
        guard let a = aimed else { return reply(["gone": true]) }; aimed = nil
        guard let (i, f, id, _) = picture(pid) else { return reply(["noscreen": true]) }
        // What the owner saw in the picture must still be there. The window may have moved, but not changed its size.
        guard id == a.window, abs(f.width - a.size.width) < 1, abs(f.height - a.size.height) < 1, let near = crop(i, a.x, a.y, f, 60, 40), unlike(small(near), a.around) < 48 else { return reply(["changed": true]) }
        let p = CGPoint(x: f.minX + a.x * f.width, y: f.minY + a.y * f.height), (e, secret) = under(pid, p); if secret { return reply(["secret": true]) }
        // The control there must be the very one that was shown, not something that came up above it since.
        guard alike(e, a.thing), same(e.map(describe) ?? [:], a.look) else { return reply(["changed": true]) }
        if let e, (get(e, "AXEnabled") as? Bool) == false { return reply(["off": true]) }
        if ended() { return reply(["stopped": true]) }
        var way = "", ok = false, before = small(i, 64)
        // In a text field AXConfirm is the Return key, so it does not count as a press.
        if let e, let act = (["AXPress", "AXPick"] + (a.look["kind"] as? String == "text field" ? [] : ["AXConfirm"])).first(where: actions(e).contains) { let r = AXUIElementPerformAction(e, act as CFString); (way, ok) = ("control", r == .success || r == .cannotComplete) }
        else {
            // A click sent to this app only. The pointer on the screen stays where it is. macOS drops a click on an app that is not in
            // front, so the app comes to the front first; if it does not, nothing is sent.
            if let no = ahead(pid) { aimed = no["inuse"] != nil ? a : nil; return reply(no) }
            // Coming to the front can bring up something else at that place.
            guard let (j, g, same, _) = picture(pid), same == id, let again = crop(j, a.x, a.y, g, 60, 40), unlike(small(again), a.around) < 48, alike(under(pid, CGPoint(x: g.minX + a.x * g.width, y: g.minY + a.y * g.height)).0, a.thing) else { return reply(["changed": true]) }
            if ended() { return reply(["stopped": true]) }
            before = small(j, 64)   // coming to the front changes the look of a window, which is no proof of anything
            guard knock(pid, id, a.x * g.width, a.y * g.height) else { return reply(["ok": false]) }
            (way, ok) = ("click", true)
        }
        Thread.sleep(forTimeInterval: 0.7)
        return reply(["ok": ok, "way": way, "moved": picture(pid).map { unlike(small($0.0, 64), before) > 12 } ?? false])
    default: break
    }
    guard let e = refs[q["ref"] as? Int ?? 0] else { return reply(["gone": true]) }
    func whole(_ e: AXUIElement) -> [String: Any] {
        var d = describe(e)
        if d["kind"] as? String != "text field" { d.merge(nature(e)) { $1 } } else if d["secret"] as? Bool != true { d.merge(limits(e)) { $1 }; if !settable(e, "AXValue") { d["by"] = "keys" } }
        return d
    }
    var owner: pid_t = 0; AXUIElementGetPid(e, &owner); let now = whole(e), look = { whole(e) }
    if owner != pid || text(e, "AXRole").isEmpty { return reply(["gone": true]) }
    if op == "describe" { return reply(["thing": now]) }
    // What the owner agreed to must still be what is there.
    guard same(now, q["expect"] as? [String: Any] ?? [:]) else { return reply(["changed": true]) }
    if now["enabled"] as? Bool == false { return reply(["off": true]) }
    if ended() { return reply(["stopped": true]) }
    var r = AXError.actionUnsupported, partly = 0, way = "control"
    if op == "press" {
        if now["kind"] as? String == "text field" { return reply(["fixed": true]) }   // its only action is the Return key
        let can = actions(e)
        if now["kind"] as? String == "row" && settable(e, "AXSelected") { r = AXUIElementSetAttributeValue(e, "AXSelected" as CFString, kCFBooleanTrue) }
        else if now["by"] as? String == "mouse" { if let no = click(pid, e, now, look) { return reply(no) }; (r, way) = (.success, "mouse") }
        else if let a = PRESSES.first(where: can.contains) { r = AXUIElementPerformAction(e, a as CFString); if r == .cannotComplete { r = .success } }
    } else if op == "pick" || op == "context" {
        // Without a choice it only tells what there is to choose, and closes the list again.
        let want = squash(q["choice"] as? String ?? ""), menu = op == "context"
        if !menu && now["kind"] as? String != "list" { return reply(["fixed": true]) }
        var items = unfold(pid, e, menu)
        if items == nil && menu { if let no = click(pid, e, now, look, right: true) { return reply(no) }; Thread.sleep(forTimeInterval: 0.3); items = unfold(pid, e, true); way = "mouse" }
        guard let items else { return reply(["nolist": true]) }
        let free = items.filter { !text($0, "AXTitle").isEmpty && (get($0, "AXEnabled") as? Bool) != false }, hit = free.filter { text($0, "AXTitle") == want }
        if want.isEmpty || hit.count != 1 || ended() { fold(pid, e); return reply(ended() ? ["stopped": true] : ["ok": false, "items": free.prefix(200).map { text($0, "AXTitle") }]) }
        AXUIElementSetMessagingTimeout(hit[0], 1); r = AXUIElementPerformAction(hit[0], kAXPressAction as CFString); if r == .cannotComplete { r = .success }
        Thread.sleep(forTimeInterval: 0.2); fold(pid, e)
    } else if op == "double" {
        if actions(e).contains("AXOpen") { r = AXUIElementPerformAction(e, "AXOpen" as CFString); if r == .cannotComplete { r = .success } }
        else { if let no = click(pid, e, now, look, times: 2) { return reply(no) }; (r, way) = (.success, "mouse") }
    } else if op == "drag" {
        guard let to = refs[q["to"] as? Int ?? 0], !CFEqual(to, e) else { return reply(["gone": true]) }
        guard same(whole(to), q["aim"] as? [String: Any] ?? [:]) else { return reply(["changed": true]) }
        if let no = click(pid, e, now, look, to: to) { return reply(no) }; (r, way) = (.success, "mouse")
    } else if op == "scroll" {
        let dir = q["direction"] as? String ?? "", across = ["left", "right"].contains(dir), back = ["up", "left", "top"].contains(dir)
        guard now["kind"] as? String == "scroll area", let b = bar(e, across), let at = share(b) else { return reply(["fixed": true]) }
        if (back && at <= 0.0001) || (!back && at >= 0.9999) { return reply(["end": true]) }
        let seen = frame(e).map { across ? $0.width : $0.height } ?? 0, all = list(e, "AXChildren").filter { text($0, "AXRole") != "AXScrollBar" }.compactMap(frame).map { across ? $0.width : $0.height }.max() ?? 0
        let page = all > seen + 1 && seen > 1 ? 0.9 * seen / (all - seen) : 0.2
        let to = dir == "top" ? 0 : dir == "bottom" ? 1 : min(1, max(0, at + (back ? -page : page)))
        if settable(b, "AXValue") { r = AXUIElementSetAttributeValue(b, "AXValue" as CFString, NSNumber(value: to)) }
        if r != .success || abs((share(b) ?? at) - at) < 0.00001 { let a = across ? (back ? "AXScrollLeftByPage" : "AXScrollRightByPage") : (back ? "AXScrollUpByPage" : "AXScrollDownByPage"); if actions(e).contains(a) { r = AXUIElementPerformAction(e, a as CFString) } }
    } else if op == "adjust" {
        guard ["slider", "stepper"].contains(now["kind"] as? String ?? "") else { return reply(["fixed": true]) }
        let a = q["direction"] as? String == "down" ? "AXDecrement" : "AXIncrement"; guard actions(e).contains(a) else { return reply(["fixed": true]) }
        for n in 0..<min(20, max(1, q["times"] as? Int ?? 1)) { if ended() { if n == 0 { return reply(["stopped": true]) }; partly = n; break }; r = AXUIElementPerformAction(e, a as CFString); Thread.sleep(forTimeInterval: 0.05) }
    } else if op == "fill" {
        if now["secret"] as? Bool == true { return reply(["secret": true]) }
        if now["by"] as? String == "keys" {
            // Typed as a person would, and only into an empty field. No line breaks or tabs: as keys they could send something or leave the field.
            let t = q["value"] as? String ?? ""; guard (now["value"] as? String ?? "").isEmpty, !t.isEmpty, !t.unicodeScalars.contains(where: { CharacterSet.controlCharacters.contains($0) || CharacterSet.newlines.contains($0) }) else { return reply(["fixed": true]) }
            if let no = click(pid, e, now, look) { return reply(no) }
            Thread.sleep(forTimeInterval: 0.2); let ax = AXUIElementCreateApplication(pid); var done = 0
            for c in t {
                // Every key goes to the field that has the cursor, so that has to be this one, each time.
                guard !ended(), (get(ax, "AXFrontmost") as? Bool) == true, alike(element(get(ax, "AXFocusedUIElement")), e) else { break }
                for down in [true, false] { let k = CGEvent(keyboardEventSource: nil, virtualKey: 0, keyDown: down), u = Array(String(c).utf16); k?.flags = []; k?.keyboardSetUnicodeString(stringLength: u.count, unicodeString: u); k?.postToPid(pid) }
                done += 1; Thread.sleep(forTimeInterval: 0.012)
            }
            if done == 0 { return reply(ended() ? ["stopped": true] : ["fixed": true]) }
            Thread.sleep(forTimeInterval: 0.7); return reply(["ok": true, "way": "keys", "partly": done < t.count ? done : 0])
        }
        guard settable(e, "AXValue") else { return reply(["fixed": true]) }
        AXUIElementSetAttributeValue(e, "AXFocused" as CFString, kCFBooleanTrue)
        r = AXUIElementSetAttributeValue(e, "AXValue" as CFString, (q["value"] as? String ?? "") as CFString)
    }
    Thread.sleep(forTimeInterval: 0.7); reply(["ok": r == .success, "partly": partly, "way": way])
}
Thread.detachNewThread {
    var rest = Data()
    while true {
        let d = wire.availableData; if d.isEmpty { leave() }; rest += d
        while let i = rest.firstIndex(of: 10) { let line = rest[..<i]; rest = Data(rest[(i + 1)...]); if let q = try? JSONSerialization.jsonObject(with: line) as? [String: Any] { work.async { take(q) } } }
    }
}
app.run()
