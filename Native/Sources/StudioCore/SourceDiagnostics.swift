// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

public struct SourceDiagnostic: Identifiable, Equatable, Sendable {
    public enum Severity: String, Sendable {
        case error, warning
    }
    public let id: String
    public let line: Int
    public let column: Int
    public let severity: Severity
    public let message: String

    public init(line: Int, column: Int = 1, severity: Severity, message: String) {
        self.id = "\(line):\(column):\(severity.rawValue):\(message)"
        self.line = max(1, line)
        self.column = max(1, column)
        self.severity = severity
        self.message = message
    }
}

/// Fast local contract diagnostics for Script Menu HTML, CSS and YAML files.
public enum SourceDiagnostics {
    private static let allowedActions = Set(["menu", "title", "chapter", "audio", "subtitle", "page"])

    public static func analyze(text: String, fileExtension: String) -> [SourceDiagnostic] {
        let ext = fileExtension.lowercased()
        switch ext {
        case "yaml", "yml": return analyzeYAML(text)
        case "html": return analyzeHTML(text)
        case "css": return analyzeCSS(text)
        default: return []
        }
    }

    private static func analyzeYAML(_ text: String) -> [SourceDiagnostic] {
        var out: [SourceDiagnostic] = []
        let lines = text.components(separatedBy: "\n")
        for (idx, raw) in lines.enumerated() {
            let lineNo = idx + 1
            let trimmed = raw.trimmingCharacters(in: .whitespaces)
            if trimmed.isEmpty || trimmed.hasPrefix("#") { continue }
            if let tabIndex = raw.firstIndex(of: "\t") {
                let col = raw.distance(from: raw.startIndex, to: tabIndex) + 1
                out.append(SourceDiagnostic(line: lineNo, column: col, severity: .error, message: "YAML does not allow tab characters; use spaces."))
            }
            let noComment = stripHashComment(raw)
            if noComment.range(of: #"(?i)\bengine\s*:\s*['\"]?bdj['\"]?\b"#, options: .regularExpression) != nil {
                out.append(SourceDiagnostic(line: lineNo, severity: .error, message: "BD-J runtime is not implemented; use 'hdmv' or 'auto'."))
            }
            if let m = noComment.range(of: #"(?i)\bend_mode\s*:\s*['\"]?([A-Za-z0-9_-]+)['\"]?"#, options: .regularExpression) {
                let slice = String(noComment[m])
                if let val = slice.split(separator: ":").last?.trimmingCharacters(in: CharacterSet(charactersIn: " '\"")),
                   !["keep", "chain", "single", "repeat"].contains(val) {
                    out.append(SourceDiagnostic(line: lineNo, severity: .error, message: "Invalid end_mode '\(val)'. Expected keep, chain, single, or repeat."))
                }
            }
            if noComment.range(of: #"https?://"#, options: .regularExpression) != nil {
                out.append(SourceDiagnostic(line: lineNo, severity: .error, message: "External URLs are not allowed; keep all assets local."))
            }
            if noComment.range(of: #":\s*[&*!][A-Za-z0-9_-]+"#, options: .regularExpression) != nil {
                out.append(SourceDiagnostic(line: lineNo, severity: .error, message: "YAML anchors, aliases, and tags are not supported."))
            }
        }
        return out
    }

    private static func analyzeHTML(_ text: String) -> [SourceDiagnostic] {
        var out: [SourceDiagnostic] = []
        let lines = text.components(separatedBy: "\n")
        var inLoop = 0
        var seenIDs: [String: Int] = [:]
        var inStyle = false

        for (idx, raw) in lines.enumerated() {
            let lineNo = idx + 1
            if raw.contains("{% for ") || raw.contains("{%- for ") { inLoop += 1 }
            if raw.contains("{% endfor") || raw.contains("{%- endfor") { inLoop = max(0, inLoop - 1) }

            let lower = raw.lowercased()
            for forbidden in ["<script", "<iframe", "<object", "<embed", "<video", "<audio", "<canvas", "<form", "<base", "<svg"] {
                if let r = lower.range(of: forbidden), isTagStart(lower, at: r) {
                    out.append(SourceDiagnostic(line: lineNo, column: lower.distance(from: lower.startIndex, to: r.lowerBound) + 1, severity: .error, message: "Unsupported HTML element '\(forbidden.dropFirst())'."))
                }
            }
            if let r = raw.range(of: #"(?i)\b(on[a-z]+|srcset|http-equiv)\s*="#, options: .regularExpression) {
                out.append(SourceDiagnostic(line: lineNo, column: raw.distance(from: raw.startIndex, to: r.lowerBound) + 1, severity: .error, message: "Inline scripts, srcset, and http-equiv are not allowed."))
            }
            if !lower.contains("<link"), let r = raw.range(of: #"(?i)\bhref\s*="#, options: .regularExpression) {
                out.append(SourceDiagnostic(line: lineNo, column: raw.distance(from: raw.startIndex, to: r.lowerBound) + 1, severity: .error, message: "Use data-action instead of href on interactive elements."))
            }
            if raw.range(of: #"https?://"#, options: .regularExpression) != nil {
                out.append(SourceDiagnostic(line: lineNo, severity: .error, message: "External URLs are not allowed; use local assets."))
            }

            if lower.contains("<style") { inStyle = true }
            if inStyle {
                out.append(contentsOf: analyzeCSSLine(raw, lineNo: lineNo))
            }
            if lower.contains("</style") { inStyle = false }

            // Literal button/element id & data-action checks
            if let idVal = firstCapture(in: raw, pattern: #"(?i)\bid\s*=\s*\"([^\"]+)\""#) ?? firstCapture(in: raw, pattern: #"(?i)\bid\s*=\s*'([^']+)'"#),
               !idVal.contains("{{") {
                if idVal.range(of: #"^[A-Za-z0-9_-]{1,64}$"#, options: .regularExpression) == nil {
                    out.append(SourceDiagnostic(line: lineNo, severity: .error, message: "Button/element id '\(idVal)' must be 1–64 ASCII letters, digits, '_' or '-'."))
                } else if inLoop == 0 {
                    if let prev = seenIDs[idVal] {
                        out.append(SourceDiagnostic(line: lineNo, severity: .warning, message: "Duplicate id '\(idVal)' (first seen on line \(prev))."))
                    } else {
                        seenIDs[idVal] = lineNo
                    }
                }
            }

            if let actionVal = firstCapture(in: raw, pattern: #"(?i)\bdata-action\s*=\s*\"([^\"]+)\""#) ?? firstCapture(in: raw, pattern: #"(?i)\bdata-action\s*=\s*'([^']+)'"#),
               !actionVal.contains("{{"), !actionVal.hasPrefix("@") {
                let head = String(actionVal.split(separator: ":", maxSplits: 1).first ?? "")
                if actionVal != "close" && !allowedActions.contains(head) {
                    out.append(SourceDiagnostic(line: lineNo, severity: .warning, message: "Unrecognized data-action '\(actionVal)'."))
                }
            }
        }
        return out
    }

    private static func analyzeCSS(_ text: String) -> [SourceDiagnostic] {
        var out: [SourceDiagnostic] = []
        let lines = text.components(separatedBy: "\n")
        var braceBalance = 0
        var lastOpenLine = 1
        for (idx, raw) in lines.enumerated() {
            let lineNo = idx + 1
            out.append(contentsOf: analyzeCSSLine(raw, lineNo: lineNo))
            for ch in raw {
                if ch == "{" {
                    if braceBalance == 0 { lastOpenLine = lineNo }
                    braceBalance += 1
                } else if ch == "}" {
                    braceBalance -= 1
                    if braceBalance < 0 {
                        out.append(SourceDiagnostic(line: lineNo, severity: .warning, message: "Unexpected closing '}' brace."))
                        braceBalance = 0
                    }
                }
            }
        }
        if braceBalance > 0 {
            out.append(SourceDiagnostic(line: lastOpenLine, severity: .warning, message: "Unclosed '{' block in CSS."))
        }
        return out
    }

    private static func analyzeCSSLine(_ raw: String, lineNo: Int) -> [SourceDiagnostic] {
        var out: [SourceDiagnostic] = []
        let trimmed = raw.trimmingCharacters(in: .whitespaces)
        if trimmed.hasPrefix("/*") || trimmed.hasPrefix("*") { return out }
        if raw.range(of: #"(?i)@import\b"#, options: .regularExpression) != nil {
            out.append(SourceDiagnostic(line: lineNo, severity: .error, message: "CSS @import is not supported; link stylesheets in HTML."))
        }
        if raw.range(of: #"(?i)\bbackdrop-filter\s*:"#, options: .regularExpression) != nil {
            out.append(SourceDiagnostic(line: lineNo, severity: .error, message: "CSS backdrop-filter is not supported in static HDMV menus."))
        }
        if raw.range(of: #"(?i)(@keyframes\b|\b(transition|animation)(-duration|-name)?\s*:)"#, options: .regularExpression) != nil {
            out.append(SourceDiagnostic(line: lineNo, severity: .warning, message: "CSS transitions and animations are rejected by the HDMV compiler."))
        }
        if raw.range(of: #"(?i)url\(\s*['\"]?https?://"#, options: .regularExpression) != nil {
            out.append(SourceDiagnostic(line: lineNo, severity: .error, message: "External URLs in url(...) are not allowed."))
        }
        return out
    }

    private static func stripHashComment(_ line: String) -> String {
        var inSingle = false, inDouble = false
        for (i, ch) in line.enumerated() {
            if ch == "'" && !inDouble { inSingle.toggle() }
            else if ch == "\"" && !inSingle { inDouble.toggle() }
            else if ch == "#" && !inSingle && !inDouble {
                return String(line.prefix(i))
            }
        }
        return line
    }

    private static func isTagStart(_ lower: String, at range: Range<String.Index>) -> Bool {
        guard range.upperBound < lower.endIndex else { return true }
        let next = lower[range.upperBound]
        return next == " " || next == ">" || next == "\t" || next == "/"
    }

    private static func firstCapture(in text: String, pattern: String) -> String? {
        guard let regex = try? NSRegularExpression(pattern: pattern),
              let match = regex.firstMatch(in: text, range: NSRange(text.startIndex..., in: text)),
              match.numberOfRanges > 1,
              let r = Range(match.range(at: 1), in: text) else { return nil }
        return String(text[r])
    }
}

/// Lightweight, sandbox-safe 1920x1080 HTML draft expander for instant preview.
public enum InlineDraftRenderer {
    private static let allowedAssetExts: Set<String> = ["png", "jpg", "jpeg", "webp", "woff", "woff2", "ttf", "otf"]

    public static func render(html: String, sourceRoot: URL?, filmNames: [String], scale: Double = 1.0, showSafeArea: Bool = true) -> String {
        var expanded = expandSampleJinja(html, filmNames: filmNames)
        if let root = sourceRoot {
            expanded = inlineLocalStylesheets(in: expanded, root: root)
            expanded = inlineLocalAssets(in: expanded, root: root)
        }
        let s = max(0.05, min(2.0, scale))
        let safeOverlay = showSafeArea
            ? "<div style=\"position:fixed;left:96px;top:54px;width:1728px;height:972px;border:2px dashed rgba(255,255,255,0.45);box-sizing:border-box;pointer-events:none;z-index:99999;\"></div>"
            : ""
        let stageCSS = """
        <style>
        html, body { margin: 0; padding: 0; overflow: hidden; background: #111; }
        #opendisc-stage { width: 1920px; height: 1080px; position: relative; transform: scale(\(s)); transform-origin: top left; overflow: hidden; }
        </style>
        """
        let csp = "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:; base-uri 'none'; form-action 'none'\">"
        return "<!doctype html><html><head>\(csp)\(stageCSS)</head><body><div id=\"opendisc-stage\">\(expanded)\(safeOverlay)</div></body></html>"
    }

    static func expandSampleJinja(_ html: String, filmNames: [String]) -> String {
        let items = filmNames.isEmpty ? ["Title 1", "Title 2", "Title 3"] : filmNames
        var out = html

        // Expand simple {% for var in collection %}...{% endfor %}
        if let regex = try? NSRegularExpression(pattern: #"\{%-?\s*for\s+([A-Za-z_][A-Za-z0-9_]*)\s+in\s+(songs|titles|items)\s*-?%\}([\s\S]*?)\{%-?\s*endfor\s*-?%\}"#) {
            let ns = out as NSString
            let matches = regex.matches(in: out, range: NSRange(location: 0, length: ns.length))
            for match in matches.reversed() {
                guard match.numberOfRanges == 4 else { continue }
                let varName = ns.substring(with: match.range(at: 1))
                let body = ns.substring(with: match.range(at: 3))
                let rendered = items.enumerated().map { idx, name in
                    body
                        .replacingOccurrences(of: "{{\(varName).name}}", with: escapeHTML(name))
                        .replacingOccurrences(of: "{{ \(varName).name }}", with: escapeHTML(name))
                        .replacingOccurrences(of: "{{\(varName).id}}", with: "film-\(idx + 1)")
                        .replacingOccurrences(of: "{{ \(varName).id }}", with: "film-\(idx + 1)")
                        .replacingOccurrences(of: "{{\(varName).number}}", with: "\(idx + 1)")
                        .replacingOccurrences(of: "{{ \(varName).number }}", with: "\(idx + 1)")
                        .replacingOccurrences(of: "{{\(varName).time}}", with: "00:0\(idx):00")
                        .replacingOccurrences(of: "{{ \(varName).time }}", with: "00:0\(idx):00")
                }.joined(separator: "\n")
                out = (out as NSString).replacingCharacters(in: match.range, with: rendered)
            }
        }

        // Replace common scalar Jinja expressions and strip remaining {% ... %} control tags
        let replacements: [(String, String)] = [
            (#"\{\{-?\s*page\.name\s*-?\}\}"#, "Main Menu"),
            (#"\{\{-?\s*page\s*-?\}\}"#, "1"),
            (#"\{\{-?\s*pages\s*-?\}\}"#, "1"),
            (#"\{\{-?\s*end_mode\s*-?\}\}"#, "chain"),
            (#"\{\{-?\s*current\.name\s*-?\}\}"#, escapeHTML(items[0])),
            (#"\{%[\s\S]*?%\}"#, ""),
            (#"\{\{[\s\S]*?\}\}"#, "Item")
        ]
        for (pattern, repl) in replacements {
            if let r = try? NSRegularExpression(pattern: pattern) {
                out = r.stringByReplacingMatches(in: out, range: NSRange(out.startIndex..., in: out), withTemplate: repl)
            }
        }
        return out
    }

    private static func inlineLocalStylesheets(in html: String, root: URL) -> String {
        guard let regex = try? NSRegularExpression(pattern: #"(?i)<link\b[^>]*\bhref\s*=\s*['\"]([^'\"]+\.css)['\"][^>]*>"#) else { return html }
        var out = html
        let matches = regex.matches(in: out, range: NSRange(out.startIndex..., in: out))
        for match in matches.reversed() {
            guard match.numberOfRanges > 1, let hrefRange = Range(match.range(at: 1), in: out),
                  let fullRange = Range(match.range, in: out) else { continue }
            let href = String(out[hrefRange])
            if let file = resolveLocal(href, root: root),
               ((try? file.resourceValues(forKeys: [.fileSizeKey]).fileSize) ?? Int.max) <= 512 * 1024,
               let css = try? String(contentsOf: file, encoding: .utf8) {
                let inlinedCSS = inlineCSSURLs(css, base: file.deletingLastPathComponent(), root: root)
                out.replaceSubrange(fullRange, with: "<style>\n\(inlinedCSS)\n</style>")
            }
        }
        return out
    }

    private static func inlineLocalAssets(in html: String, root: URL) -> String {
        var out = inlineCSSURLs(html, base: root, root: root)
        guard let srcRegex = try? NSRegularExpression(pattern: #"(?i)\bsrc\s*=\s*['\"]([^'\"]+)['\"]"#) else { return out }
        let matches = srcRegex.matches(in: out, range: NSRange(out.startIndex..., in: out))
        for match in matches.reversed() {
            guard match.numberOfRanges > 1, let r = Range(match.range(at: 1), in: out) else { continue }
            let ref = String(out[r])
            if let uri = dataURI(for: ref, base: root, root: root) {
                out.replaceSubrange(r, with: uri)
            }
        }
        return out
    }

    private static func inlineCSSURLs(_ css: String, base: URL, root: URL) -> String {
        guard let regex = try? NSRegularExpression(pattern: #"(?i)url\(\s*['\"]?([^)'\"]+)['\"]?\s*\)"#) else { return css }
        var out = css
        let matches = regex.matches(in: out, range: NSRange(out.startIndex..., in: out))
        for match in matches.reversed() {
            guard match.numberOfRanges > 1, let r = Range(match.range(at: 1), in: out) else { continue }
            let ref = String(out[r]).trimmingCharacters(in: .whitespaces)
            if let uri = dataURI(for: ref, base: base, root: root) {
                out.replaceSubrange(r, with: uri)
            }
        }
        return out
    }

    private static func resolveLocal(_ ref: String, root: URL, base: URL? = nil) -> URL? {
        guard !ref.isEmpty, !ref.contains("://"), !ref.hasPrefix("/"), !ref.hasPrefix("\\"),
              !ref.hasPrefix("data:"), !ref.contains("?"), !ref.contains("#") else { return nil }
        let rootResolved = root.resolvingSymlinksInPath().standardizedFileURL
        let candidate = (base ?? rootResolved).appendingPathComponent(ref).resolvingSymlinksInPath().standardizedFileURL
        guard candidate.path.hasPrefix(rootResolved.path + "/"),
              FileManager.default.fileExists(atPath: candidate.path) else { return nil }
        return candidate
    }

    private static func dataURI(for ref: String, base: URL, root: URL) -> String? {
        guard let file = resolveLocal(ref, root: root, base: base),
              allowedAssetExts.contains(file.pathExtension.lowercased()),
              ((try? file.resourceValues(forKeys: [.fileSizeKey]).fileSize) ?? Int.max) <= 8 * 1024 * 1024,
              let data = try? Data(contentsOf: file) else { return nil }
        let mime: String
        switch file.pathExtension.lowercased() {
        case "png": mime = "image/png"
        case "jpg", "jpeg": mime = "image/jpeg"
        case "webp": mime = "image/webp"
        case "woff": mime = "font/woff"
        case "woff2": mime = "font/woff2"
        case "ttf": mime = "font/ttf"
        case "otf": mime = "font/otf"
        default: mime = "application/octet-stream"
        }
        return "data:\(mime);base64,\(data.base64EncodedString())"
    }

    private static func escapeHTML(_ s: String) -> String {
        s.replacingOccurrences(of: "&", with: "&amp;")
            .replacingOccurrences(of: "<", with: "&lt;")
            .replacingOccurrences(of: ">", with: "&gt;")
    }
}
