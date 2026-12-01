// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import Foundation
import CryptoKit

private struct AnyCDKey: CodingKey {
    let stringValue: String
    var intValue: Int? { nil }
    init?(stringValue: String) { self.stringValue = stringValue }
    init?(intValue: Int) { return nil }
}
private func checkKeys(_ decoder: Decoder, _ allowed: Set<String>) throws {
    let keys = try decoder.container(keyedBy: AnyCDKey.self).allKeys.map(\.stringValue)
    let unknown = Set(keys).subtracting(allowed)
    guard unknown.isEmpty else { throw EngineError.invalid("Unsupported Audio CD fields: " + unknown.sorted().joined(separator: ", ")) }
}
private extension KeyedDecodingContainer {
    func value<T: Decodable>(_ type: T.Type, _ key: Key, default fallback: T) throws -> T {
        try contains(key) ? decode(type, forKey: key) : fallback
    }
}

public struct AudioCDTrack: Codable, Identifiable, Equatable, Sendable {
    public var id: String { source + ":" + String(start) } // UI rows use their ordinal for repeated ranges.
    public var source: String
    public var title = "", performer = "", isrc = ""
    public var start = 0
    public var end: Int?
    public var silence_sectors = 0, index00_sectors = 0
    public var pad = false
    public init(source: String, title: String = "") { self.source = source; self.title = title }
    enum CodingKeys: String, CodingKey { case source, title, performer, isrc, start, end, silence_sectors, index00_sectors, pad }
    public init(from decoder: Decoder) throws {
        try checkKeys(decoder, ["source", "title", "performer", "isrc", "start", "end", "silence_sectors", "index00_sectors", "pad"])
        let c = try decoder.container(keyedBy: CodingKeys.self)
        source = try c.decode(String.self, forKey: .source)
        title = try c.value(String.self, .title, default: ""); performer = try c.value(String.self, .performer, default: "")
        isrc = try c.value(String.self, .isrc, default: ""); start = try c.value(Int.self, .start, default: 0)
        end = try c.decodeIfPresent(Int.self, forKey: .end)
        silence_sectors = try c.value(Int.self, .silence_sectors, default: 0); index00_sectors = try c.value(Int.self, .index00_sectors, default: 0)
        pad = try c.value(Bool.self, .pad, default: false)
    }
}
public struct AudioCDProject: Codable, Equatable, Sendable {
    public var schema = "opendisc-cdda-1"
    public var title = "Audio CD", performer = "", catalog = ""
    public var minutes = 80
    public var tracks: [AudioCDTrack] = []
    public init() {}
    enum CodingKeys: String, CodingKey { case schema, title, performer, catalog, minutes, tracks }
    public init(from decoder: Decoder) throws {
        try checkKeys(decoder, ["schema", "title", "performer", "catalog", "minutes", "tracks"])
        let c = try decoder.container(keyedBy: CodingKeys.self)
        schema = try c.decode(String.self, forKey: .schema); tracks = try c.decode([AudioCDTrack].self, forKey: .tracks)
        title = try c.value(String.self, .title, default: "Audio CD"); performer = try c.value(String.self, .performer, default: "")
        catalog = try c.value(String.self, .catalog, default: ""); minutes = try c.value(Int.self, .minutes, default: 80)
    }
    public static func load(_ url: URL) throws -> Self {
        let data = try Data(contentsOf: url)
        guard data.count <= 2*1024*1024 else { throw EngineError.invalid("CD project JSON is too large") }
        var project = try JSONDecoder().decode(Self.self, from: data)
        guard project.schema == "opendisc-cdda-1" else { throw EngineError.invalid("Expected an M4 Audio CD project") }
        for i in project.tracks.indices {
            let path = NSString(string: project.tracks[i].source).expandingTildeInPath
            project.tracks[i].source = (path.hasPrefix("/") ? URL(fileURLWithPath: path) : url.deletingLastPathComponent().appendingPathComponent(path)).resolvingSymlinksInPath().path
        }
        return project
    }
    public func saveNew(_ url: URL) throws {
        let encoder = JSONEncoder(); encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        try encoder.encode(self).write(to: url, options: .withoutOverwriting)
    }
}

public struct AudioCDHistory: Sendable {
    private var undo: [AudioCDProject] = []
    private var redo: [AudioCDProject] = []
    private var restoring = false
    public init() {}
    public var canUndo: Bool { !undo.isEmpty }
    public var canRedo: Bool { !redo.isEmpty }
    public mutating func reset() {
        undo.removeAll(); redo.removeAll(); restoring = false
    }
    public mutating func record(from old: AudioCDProject?, to new: AudioCDProject?) {
        if restoring { restoring = false; return }
        guard let old, let new, old != new else { return }
        undo.append(old)
        if undo.count > 40 { undo.removeFirst() }
        redo.removeAll()
    }
    public mutating func restore(current: AudioCDProject, redo forward: Bool) -> AudioCDProject? {
        guard let target = forward ? redo.popLast() : undo.popLast() else { return nil }
        if forward { undo.append(current) } else { redo.append(current) }
        restoring = true
        return target
    }
}
public struct AudioCDRow: Sendable {
    public let number: Int, start: Int, end: Int, pad: Int, gap: Int, recordedGap: Int, offset: Int, index01: Int, sectors: Int
    public let info: PCMFile
    public var index00: Int? { gap > 0 || recordedGap > 0 ? offset : nil }
}
public struct AudioCDLayout: Sendable {
    public let rows: [AudioCDRow]
    public let sectors: Int
    public let warnings: [String]
}

public enum NativeAudioCD {
    public static func time(_ sectors: Int) -> String { String(format: "%02d:%02d:%02d", sectors/4500, sectors/75%60, sectors%75) }
    private static func text(_ value: String) throws {
        guard value.unicodeScalars.count <= 160, !value.unicodeScalars.contains(where: { $0.value < 32 || $0.value == 127 || $0.value == 34 }) else {
            throw EngineError.invalid("CUE text allows at most 160 characters and no quotes/control characters")
        }
    }
    public static func plan(_ project: AudioCDProject) throws -> AudioCDLayout {
        guard project.schema == "opendisc-cdda-1", [74, 80].contains(project.minutes), (1...99).contains(project.tracks.count) else { throw EngineError.invalid("Choose 1–99 tracks and 74/80 minute media") }
        try text(project.title); try text(project.performer)
        guard project.catalog.isEmpty || project.catalog.range(of: "^[0-9]{13}$", options: .regularExpression) != nil else { throw EngineError.invalid("CATALOG must contain 13 digits") }
        var rows: [AudioCDRow] = [], warnings: [String] = []; var cursor = 0
        var cache: [String: PCMFile] = [:]
        for (i, track) in project.tracks.enumerated() {
            try Task.checkCancellation(); try text(track.title); try text(track.performer)
            guard track.isrc.isEmpty || track.isrc.range(of: "^[A-Z]{2}[A-Z0-9]{3}[0-9]{7}$", options: .regularExpression) != nil else { throw EngineError.invalid("ISRC must be uppercase CCXXXYYNNNNN") }
            let path = URL(fileURLWithPath: track.source).resolvingSymlinksInPath()
            let info = try cache[path.path] ?? NativePCM.inspect(path); cache[path.path] = info
            let end = track.end ?? info.frames, gap = track.silence_sectors, recorded = track.index00_sectors
            guard track.start >= 0, track.start < end, end <= info.frames, (0...360000).contains(gap), (0...360000).contains(recorded), !(gap > 0 && recorded > 0), i != 0 || (gap == 0 && recorded == 0) else {
                throw EngineError.invalid("Track \(i+1): invalid source range or pregap; track 1 uses the recorder's initial pregap")
            }
            let samples = end-track.start, pad = (588-samples%588)%588
            guard pad == 0 || track.pad else { throw EngineError.invalid("Track \(i+1): not CD-sector aligned; adjust the range or explicitly allow \(pad) zero samples") }
            guard samples-recorded*588 >= 300*588 else { throw EngineError.invalid("Track \(i+1): at least 4 seconds of source audio after INDEX 01 required") }
            let sectors = gap+(samples+pad)/588
            rows.append(AudioCDRow(number: i+1, start: track.start, end: end, pad: pad, gap: gap, recordedGap: recorded, offset: cursor, index01: cursor+gap+recorded, sectors: sectors, info: info))
            cursor += sectors
            guard cursor <= (project.minutes == 74 ? 333000 : 360000) else { throw EngineError.invalid("Program exceeds nominal CD capacity") }
            if pad > 0 { warnings.append("Track \(i+1): explicit zero padding: \(pad) stereo sample frames.") }
        }
        if ([project.title, project.performer] + project.tracks.flatMap { [$0.title, $0.performer] }).contains(where: { !$0.unicodeScalars.allSatisfy(\.isASCII) }) { warnings.append("UTF-8 CUE metadata requires a compatible burner/CD-Text encoding.") }
        return AudioCDLayout(rows: rows, sectors: cursor, warnings: warnings)
    }
    public static func cue(_ project: AudioCDProject, layout: AudioCDLayout, kind: String) -> String {
        var lines: [String] = []
        func text(_ key: String, _ value: String, indent: String = "") { if !value.isEmpty { lines.append("\(indent)\(key) \"\(value)\"") } }
        if !project.catalog.isEmpty { lines.append("CATALOG " + project.catalog) }
        text("TITLE", project.title); text("PERFORMER", project.performer)
        lines.append("FILE \"Album.\(kind)\" \(kind == "bin" ? "BINARY" : "WAVE")")
        for (track, row) in zip(project.tracks, layout.rows) {
            lines.append(String(format: "  TRACK %02d AUDIO", row.number)); text("TITLE", track.title, indent: "    "); text("PERFORMER", track.performer, indent: "    ")
            if !track.isrc.isEmpty { lines.append("    ISRC " + track.isrc) }
            if let index = row.index00 { lines.append("    INDEX 00 " + time(index)) }
            lines.append("    INDEX 01 " + time(row.index01))
        }
        return lines.joined(separator: "\n") + "\n"
    }
    private static func header(_ bytes: Int) -> Data {
        var data = Data()
        func tag(_ value: String) { data.append(contentsOf: value.utf8) }
        func n(_ value: Int, _ width: Int) { for i in 0..<width { data.append(UInt8(truncatingIfNeeded: value >> (i*8))) } }
        tag("RIFF"); n(bytes+36, 4); tag("WAVEfmt "); n(16, 4); n(1, 2); n(2, 2); n(44100, 4); n(176400, 4); n(4, 2); n(16, 2); tag("data"); n(bytes, 4)
        return data
    }
    public static func digest(_ url: URL, offset: UInt64 = 0) throws -> String {
        let handle = try FileHandle(forReadingFrom: url); defer { try? handle.close() }
        try handle.seek(toOffset: offset); var hash = SHA256()
        while let data = try handle.read(upToCount: 1024*1024), !data.isEmpty { try Task.checkCancellation(); hash.update(data: data) }
        return hash.finalize().map { String(format: "%02x", $0) }.joined()
    }
    private static func json(_ object: Any, to url: URL) throws {
        try JSONSerialization.data(withJSONObject: object, options: [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]).write(to: url, options: .withoutOverwriting)
    }
    /// Staged streaming export; source PCM is copied byte for byte, with explicit gaps/pad only.
    public static func export(_ project: AudioCDProject, parent: URL, mode: String = "both", progress: @Sendable (Double) -> Void = { _ in }) throws -> URL {
        let parent = parent.resolvingSymlinksInPath()
        guard ["bin", "wav", "both"].contains(mode) else { throw EngineError.invalid("Choose BIN, WAV or both") }
        let layout = try plan(project), fm = FileManager.default, bytes = layout.sectors*2352
        try fm.createDirectory(at: parent, withIntermediateDirectories: true)
        let free = (try fm.attributesOfFileSystem(forPath: parent.path)[.systemFreeSize] as? NSNumber)?.int64Value ?? 0
        guard free >= Int64(bytes*(mode == "both" ? 2 : 1)+1024*1024) else { throw EngineError.invalid("Insufficient storage for CD master") }
        let stage = parent.appendingPathComponent(".native-cd-"+UUID().uuidString)
        try fm.createDirectory(at: stage, withIntermediateDirectories: false, attributes: [.posixPermissions: 0o700])
        defer { try? fm.removeItem(at: stage) }
        let kinds = mode == "both" ? ["bin", "wav"] : [mode]
        var hashes: [String] = [], lows: [Int] = [], highs: [Int] = [], scales: [Int] = []
        var warnings = layout.warnings
        var whole = SHA256(), done = 0
        let primary = stage.appendingPathComponent("Album."+kinds[0])
        guard fm.createFile(atPath: primary.path, contents: nil) else { throw EngineError.invalid("Cannot create PCM output") }
        let out = try FileHandle(forWritingTo: primary)
        do {
            if kinds[0] == "wav" { try out.write(contentsOf: header(bytes)) }
            func write(_ data: Data) throws { try Task.checkCancellation(); try out.write(contentsOf: data); whole.update(data: data); done += data.count; progress(0.6*Double(done)/Double(bytes)) }
            func zero(_ count: Int) throws {
                var remaining = count
                while remaining > 0 { let n = min(1024*1024, remaining); try write(Data(count: n)); remaining -= n }
            }
            for row in layout.rows {
                try row.info.checkUnchanged(); try zero(row.gap*2352)
                let input = try FileHandle(forReadingFrom: row.info.url); defer { try? input.close() }
                try input.seek(toOffset: row.info.offset+UInt64(row.start*4))
                var remaining = (row.end-row.start)*4, hash = SHA256(), low = 32767, high = -32768, full = 0
                while remaining > 0 {
                    let n = min(1024*1024, remaining), data = try input.read(upToCount: n) ?? Data()
                    guard data.count == n else { throw EngineError.invalid("Truncated source PCM") }
                    data.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in
                        for i in stride(from: 0, to: raw.count, by: 2) {
                            let sample = Int(Int16(bitPattern: UInt16(raw[i]) | UInt16(raw[i+1]) << 8))
                            low = min(low, sample); high = max(high, sample); if sample == -32768 || sample == 32767 { full += 1 }
                        }
                    }
                    hash.update(data: data); try write(data); remaining -= n
                }
                hashes.append(hash.finalize().map { String(format: "%02x", $0) }.joined()); lows.append(low); highs.append(high); scales.append(full)
                if full > 0 { warnings.append(String(format: "Track %02d: %d full-scale individual samples (possible clipping, not proof). No gain change applied.", row.number, full)) }
                try zero(row.pad*4); try row.info.checkUnchanged()
            }
            try out.synchronize(); try out.close()
        } catch { try? out.close(); throw error }
        let pcmHash = whole.finalize().map { String(format: "%02x", $0) }.joined()
        if mode == "both" {
            let wav = stage.appendingPathComponent("Album.wav")
            guard fm.createFile(atPath: wav.path, contents: header(bytes)) else { throw EngineError.invalid("Cannot create WAV output") }
            let output = try FileHandle(forWritingTo: wav), input = try FileHandle(forReadingFrom: primary)
            defer { try? output.close(); try? input.close() }
            try output.seekToEnd()
            while let data = try input.read(upToCount: 1024*1024), !data.isEmpty { try Task.checkCancellation(); try output.write(contentsOf: data) }
            try output.synchronize(); try output.close()
        }
        for kind in kinds {
            try cue(project, layout: layout, kind: kind).write(to: stage.appendingPathComponent("Album-\(kind).cue"), atomically: false, encoding: .utf8)
            let payload = stage.appendingPathComponent("Album."+kind)
            let offset: UInt64 = kind == "wav" ? try NativePCM.inspect(payload).offset : 0
            guard try digest(payload, offset: offset) == pcmHash else { throw EngineError.invalid("CD readback PCM mismatch") }
        }
        let reports = stage.appendingPathComponent("Reports"); try fm.createDirectory(at: reports, withIntermediateDirectories: false)
        try project.saveNew(reports.appendingPathComponent("project.cdproj"))
        let limits = ["No physical CD or Open Burning Suite import test performed.", "CUE BINARY uses little-endian 16-bit stereo. Confirm burner interpretation.", "CD-Text and lead-in/subchannel writing depend on the burner.", "No resampling, gain processing, HTOA or mixed-mode output."]
        let instructions = "Open Burning Suite: select Album-bin.cue with Album.bin beside it (or Album-wav.cue where supported). Use DAO/SAO with no extra gaps. Inspect INDEX 00/01 and metadata before burning.\n"
        try instructions.write(to: reports.appendingPathComponent("burn-instructions.txt"), atomically: false, encoding: .utf8)
        try ("Native Swift CD master: \(layout.sectors) sectors, PCM SHA-256 \(pcmHash)\n"+limits.joined(separator: "\n")).write(to: reports.appendingPathComponent("mastering-report.txt"), atomically: false, encoding: .utf8)
        var rows: [[String: Any]] = []
        for (i, row) in layout.rows.enumerated() {
            rows.append(["number": row.number, "source": row.info.url.path, "source_start": row.start, "source_end": row.end, "pad_samples": row.pad, "silence_sectors": row.gap, "index00_sectors": row.recordedGap, "offset": row.offset, "index00": row.index00.map { $0 as Any } ?? NSNull(), "index01": row.index01, "sectors": row.sectors, "source_pcm_sha256": hashes[i], "sample_min": lows[i], "sample_max": highs[i], "full_scale_samples": scales[i]])
        }
        let paths = (fm.enumerator(at: stage, includingPropertiesForKeys: [.isRegularFileKey])?.allObjects as? [URL] ?? []).filter { (try? $0.resourceValues(forKeys: [.isRegularFileKey]).isRegularFile) == true }.sorted { $0.path < $1.path }
        var files: [String: String] = [:]
        for url in paths { files[String(url.path.dropFirst(stage.path.count+1))] = try digest(url) }
        try json(["schema": "opendisc-cdda-master-1", "created_utc": ISO8601DateFormatter().string(from: Date()), "minutes": project.minutes, "sectors": layout.sectors, "pcm_sha256": pcmHash, "kinds": kinds, "tracks": rows, "obs_input": "Album-\(kinds[0]).cue", "warnings": warnings, "limits": limits, "files": files], to: reports.appendingPathComponent("manifest.json"))
        let sums = files.keys.sorted().map { "\(files[$0]!)  \($0)\n" }.joined()+"\(try digest(reports.appendingPathComponent("manifest.json")))  Reports/manifest.json\n"
        try sums.write(to: stage.appendingPathComponent("SHA256SUMS.txt"), atomically: false, encoding: .utf8)
        for row in layout.rows { try row.info.checkUnchanged() }; try Task.checkCancellation()
        let final = parent.appendingPathComponent("AudioCD_Master_"+UUID().uuidString.replacingOccurrences(of: "-", with: "").lowercased())
        try fm.moveItem(at: stage, to: final); progress(1); return final
    }
}
#endif
