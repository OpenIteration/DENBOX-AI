// Downloads of DENBOX Browser, apart from the window, so that tests/test_browsersave.py can try them on their own.
import Foundation

/// A download is written aside, on the same disk. The file of the chosen name stays as it is until the new one is complete.
struct Saving {
    let to: URL, part: URL
    init(_ to: URL) throws {
        self.to = to
        part = try FileManager.default.url(for: .itemReplacementDirectory, in: .userDomainMask, appropriateFor: to.deletingLastPathComponent(), create: true).appendingPathComponent(to.lastPathComponent)
    }
    /// The download is complete: it takes its place.
    func keep() throws {
        defer { drop() }
        if FileManager.default.fileExists(atPath: to.path) { _ = try FileManager.default.replaceItemAt(to, withItemAt: part, options: .usingNewMetadataOnly) }
        else { try FileManager.default.moveItem(at: part, to: to) }
    }
    /// It is not complete: what there is of it goes.
    func drop() { try? FileManager.default.removeItem(at: part.deletingLastPathComponent()) }
}

/// What a site sent instead of the file, or nil when it sent the file: an error page is not saved under the name of the file.
func refusedBySite(_ r: URLResponse) -> String? {
    guard let status = (r as? HTTPURLResponse)?.statusCode, status != 0, !(200...299).contains(status) else { return nil }
    return "The site answered with an error (\(status)) instead of the file. Nothing was saved."
}

/// A file that a page puts together itself (blob: or data:) and offers for download. It comes from that page, so it is as trusted as the page: https only.
func madeByPage(_ scheme: String?, download: Bool, from: String?) -> Bool {
    download && ["blob", "data"].contains(scheme ?? "") && from == "https"
}
