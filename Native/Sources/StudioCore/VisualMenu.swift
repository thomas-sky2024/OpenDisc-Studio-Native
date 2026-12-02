// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

public struct VisualMenuState: Codable, Equatable, Sendable {
    public var fill: String
    public var text: String
    public var border: String
    public var opacity: Int
}
public struct VisualMenuElement: Codable, Identifiable, Equatable, Sendable {
    public var id: String
    public var kind: String
    public var role: String?
    public var label: String
    public var action: String
    public var box: [Int]
    public var font_size: Int
    public var font_family: String?
    public var font_weight: Int?
    public var italic: Bool?
    public var radius: Int
    public var normal: VisualMenuState
    public var selected: VisualMenuState
    public var activated: VisualMenuState
}
public struct VisualMenuPage: Codable, Identifiable, Equatable, Sendable {
    public var id: String
    public var name: String
    public var film_id: String?
    public var color: String
    public var secondary: String
    public var gradient: Bool
    public var image: String
    public var image_opacity: Int
    public var elements: [VisualMenuElement]
}
public struct VisualMenuDocument: Codable, Equatable, Sendable {
    public var format: String
    public var version: Int
    public var engine: String
    public var preset: String
    public var theme: String?
    public var main: String
    public var end_mode: String
    public var order: [String]
    public var pages: [VisualMenuPage]
    public var node_positions: [String: [Int]]?
}
public struct VisualMenuSession: Decodable, Sendable {
    public struct Target: Decodable, Identifiable, Sendable {
        public let id: String
        public let label: String
        public init(id: String, label: String) { self.id = id; self.label = label }
    }
    public var document: VisualMenuDocument
    public let targets: [Target]
}

extension VisualMenuDocument {
    /// Add project titles in project order, retaining the authored playback
    /// order and every page, element and connection. Source export stays explicit.
    @discardableResult
    public mutating func includeNewFilms(from targets: [VisualMenuSession.Target]) throws -> [String] {
        let filmIDs = targets.filter { $0.id.hasPrefix("title:") }.map { String($0.id.dropFirst(6)) }
        let available = Set(filmIDs)
        guard !order.isEmpty, Set(order).count == order.count,
              Set(order).isSubset(of: available), available.count == filmIDs.count else {
            throw EngineError.invalid("Some films in this design are missing or duplicated. Open the matching project or correct its film links before exporting.")
        }
        let existing = Set(order)
        let added = filmIDs.filter { !existing.contains($0) }
        order.append(contentsOf: added)
        return added
    }

    public struct StreamSyncReport: Equatable, Sendable {
        public let brokenButtons: Int
        public let newStreamTargets: Int
        public var needsAttention: Bool { brokenButtons > 0 || newStreamTargets > 0 }
    }

    /// Safely refresh default stream labels, film summary notes, and node_positions,
    /// then report deleted (broken) targets and newly added audio/subtitle targets.
    @discardableResult
    public mutating func reconcileStreams(with targets: [VisualMenuSession.Target], films: [DiscSummary.Film]? = nil) -> StreamSyncReport {
        let allowed = Set(targets.map(\.id))
        let pageIDs = Set(pages.map { "menu:" + $0.id })
        let validGraphKeys = allowed.union(pageIDs)

        if var positions = node_positions {
            positions = positions.filter { validGraphKeys.contains($0.key) }
            node_positions = positions.isEmpty ? nil : positions
        }

        let targetMap = Dictionary(uniqueKeysWithValues: targets.map { ($0.id, $0.label) })
        let filmByID = Dictionary(uniqueKeysWithValues: (films ?? []).map { ($0.id, $0) })

        for pi in pages.indices {
            if let fid = pages[pi].film_id, let film = filmByID[fid],
               let ni = pages[pi].elements.firstIndex(where: { $0.id == "note" && $0.kind == "text" }),
               pages[pi].elements[ni].label.range(of: #"^\d+ chapters? · \d+ audio · \d+ subtitles?$"#, options: .regularExpression) != nil {
                pages[pi].elements[ni].label = "\(film.chapters) chapters · \(film.audio) audio · \(film.subtitles) subtitles"
            }

            for ei in pages[pi].elements.indices where pages[pi].elements[ei].kind == "button" {
                let action = pages[pi].elements[ei].action
                let prefix = action.split(separator: ":", maxSplits: 1).first.map(String.init) ?? ""
                if (prefix == "audio" || prefix == "subtitle"), !action.hasSuffix(":off"),
                   allowed.contains(action),
                   let fullLabel = targetMap[action],
                   let lang = Self.extractStreamLang(from: fullLabel) {
                    let current = pages[pi].elements[ei].label
                    let expectedPrefix = prefix == "audio" ? "Audio · " : "Subtitle · "
                    if current.hasPrefix(expectedPrefix) {
                        let oldSuffix = String(current.dropFirst(expectedPrefix.count))
                        if oldSuffix.range(of: #"^[A-Z]{2,3}$"#, options: .regularExpression) != nil && oldSuffix != lang.uppercased() {
                            pages[pi].elements[ei].label = expectedPrefix + lang.uppercased()
                        }
                    }
                }
            }
        }

        return streamSyncReport(with: targets)
    }

    /// Inspect current button actions against targets without mutating the document.
    public func streamSyncReport(with targets: [VisualMenuSession.Target]) -> StreamSyncReport {
        let allowed = Set(targets.map(\.id))
        var broken = 0
        var referenced = Set<String>()
        for page in pages {
            for element in page.elements where element.kind == "button" {
                let action = element.action
                referenced.insert(action)
                let prefix = action.split(separator: ":", maxSplits: 1).first.map(String.init) ?? ""
                if ["audio", "subtitle", "chapter", "title"].contains(prefix) && !allowed.contains(action) {
                    broken += 1
                }
            }
        }
        let newStreams = targets.filter { target in
            (target.id.hasPrefix("audio:") || (target.id.hasPrefix("subtitle:") && !target.id.hasSuffix(":off")))
                && !referenced.contains(target.id)
        }.count
        return StreamSyncReport(brokenButtons: broken, newStreamTargets: newStreams)
    }

    /// Rebuild track buttons on existing tracks pages from the current project audio/subtitle targets.
    @discardableResult
    public mutating func syncTrackPages(from targets: [VisualMenuSession.Target]) -> Int {
        guard let templateButton = pages.flatMap(\.elements).first(where: { $0.kind == "button" }) else { return 0 }
        var updatedPages = 0

        for (filmIndex, fid) in order.enumerated() {
            var choices: [(action: String, label: String)] = []
            for t in targets where t.id.hasPrefix("audio:\(fid):") {
                let lang = Self.extractStreamLang(from: t.label)?.uppercased() ?? "UND"
                choices.append((t.id, "Audio · \(lang)"))
            }
            let subs = targets.filter { $0.id.hasPrefix("subtitle:\(fid):") && !$0.id.hasSuffix(":off") }
            if !subs.isEmpty {
                choices.append(("subtitle:\(fid):off", "Subtitles off"))
                for t in subs {
                    let lang = Self.extractStreamLang(from: t.label)?.uppercased() ?? "UND"
                    choices.append((t.id, "Subtitle · \(lang)"))
                }
            }

            let matchingIndices = pages.indices.filter { pi in
                pages[pi].film_id == fid && (
                    pages[pi].id.hasPrefix("tracks-")
                    || pages[pi].elements.contains { $0.kind == "button" && ($0.action.hasPrefix("audio:\(fid):") || $0.action.hasPrefix("subtitle:\(fid):")) }
                )
            }
            guard !matchingIndices.isEmpty else { continue }

            let groups: [[(action: String, label: String)]] = stride(from: 0, to: choices.count, by: 6).map {
                Array(choices[$0..<min($0 + 6, choices.count)])
            }
            let baseGroup = groups.isEmpty ? [[]] : groups

            for (gIdx, group) in baseGroup.enumerated() where gIdx < matchingIndices.count {
                let pi = matchingIndices[gIdx]
                let sampleBtn = pages[pi].elements.first(where: { $0.kind == "button" && ($0.action.hasPrefix("audio:") || $0.action.hasPrefix("subtitle:")) }) ?? templateButton
                // Keep text elements and non-stream buttons (Back / Previous / Next)
                var kept = pages[pi].elements.filter { el in
                    if el.kind != "button" { return true }
                    return !(el.action.hasPrefix("audio:") || el.action.hasPrefix("subtitle:"))
                }
                let insertPos = kept.firstIndex(where: { $0.kind == "button" }) ?? kept.count
                var newButtons: [VisualMenuElement] = []
                for (j, item) in group.enumerated() {
                    var btn = sampleBtn
                    btn.id = "track-\(j + 1)"
                    if kept.contains(where: { $0.id == btn.id }) || newButtons.contains(where: { $0.id == btn.id }) {
                        btn.id = "track-\(filmIndex + 1)-\(gIdx + 1)-\(j + 1)"
                    }
                    btn.role = nil
                    btn.kind = "button"
                    btn.label = item.label
                    btn.action = item.action
                    btn.box = Self.presetSlotBox(preset: preset, index: j)
                    newButtons.append(btn)
                }
                kept.insert(contentsOf: newButtons, at: insertPos)
                pages[pi].elements = kept
                updatedPages += 1
            }
        }
        return updatedPages
    }

    private static func extractStreamLang(from targetLabel: String) -> String? {
        let parts = targetLabel.components(separatedBy: " · ")
        guard parts.count >= 4 else { return nil }
        return parts[parts.count - 2]
    }

    private static func presetSlotBox(preset: String, index: Int) -> [Int] {
        switch preset {
        case "sidebar": return [120, 140 + index * 130, 560, 104]
        case "gallery": return [120 + (index % 3) * 580, 360 + (index / 3) * 210, 520, 180]
        case "cards": return [120 + (index % 2) * 840, 360 + (index / 2) * 150, 800, 120]
        case "minimal": return [120, 340 + index * 100, 900, 84]
        default: return [120, 340 + index * 100, 720, 84]
        }
    }
}

/// Bounded document undo; a continuous canvas drag is one reversible action.
public struct VisualMenuHistory: Sendable {
    private var undo: [VisualMenuDocument] = []
    private var redo: [VisualMenuDocument] = []
    private var dragStart: VisualMenuDocument?
    private var ignoreNext: VisualMenuDocument?
    private var restoring = false
    public init() {}
    public var canUndo: Bool { !undo.isEmpty && dragStart == nil }
    public var canRedo: Bool { !redo.isEmpty && dragStart == nil }
    private mutating func push(_ document: VisualMenuDocument) {
        undo.append(document)
        if undo.count > 30 { undo.removeFirst() }
        redo.removeAll()
    }
    public mutating func record(from old: VisualMenuDocument?, to new: VisualMenuDocument?) {
        if restoring { restoring = false; return }
        if let ignoreNext { self.ignoreNext = nil; if new == ignoreNext { return } }
        guard dragStart == nil, let old, let new, old != new else { return }
        push(old)
    }
    public mutating func beginDrag(_ current: VisualMenuDocument) { if dragStart == nil { dragStart = current } }
    public mutating func endDrag(_ current: VisualMenuDocument) {
        guard let start = dragStart else { return }
        dragStart = nil
        if start != current { push(start); ignoreNext = current }
    }
    public mutating func restore(current: VisualMenuDocument, redo forward: Bool) -> VisualMenuDocument? {
        guard dragStart == nil, let value = forward ? redo.popLast() : undo.popLast() else { return nil }
        if forward { undo.append(current) } else { redo.append(current) }
        ignoreNext = nil; restoring = true
        return value
    }
}

public enum VisualAlignment: String, CaseIterable, Sendable {
    case left, centerX, right, top, centerY, bottom
}

public enum VisualAxis: String, CaseIterable, Sendable {
    case horizontal, vertical
}

public extension VisualMenuPage {
    static let safeMinX = 96
    static let safeMinY = 54
    static let safeMaxX = 1824
    static let safeMaxY = 1026
    static let minElementWidth = 48
    static let minElementHeight = 32

    static func snap(_ value: Int, grid: Int = 8) -> Int {
        Int((Double(value) / Double(grid)).rounded()) * grid
    }

    static func clampedBox(_ box: [Int]) -> [Int] {
        guard box.count == 4 else { return box }
        let w = max(minElementWidth, min(safeMaxX - safeMinX, box[2]))
        let h = max(minElementHeight, min(safeMaxY - safeMinY, box[3]))
        let x = max(safeMinX, min(safeMaxX - w, box[0]))
        let y = max(safeMinY, min(safeMaxY - h, box[1]))
        return [x, y, w, h]
    }

    mutating func moveElements(ids: Set<String>, dx: Int, dy: Int) {
        let targets = elements.indices.filter { ids.contains(elements[$0].id) && elements[$0].box.count == 4 }
        guard !targets.isEmpty else { return }
        var minDx = Int.min, maxDx = Int.max, minDy = Int.min, maxDy = Int.max
        for i in targets {
            let b = elements[i].box
            minDx = max(minDx, Self.safeMinX - b[0])
            maxDx = min(maxDx, Self.safeMaxX - (b[0] + b[2]))
            minDy = max(minDy, Self.safeMinY - b[1])
            maxDy = min(maxDy, Self.safeMaxY - (b[1] + b[3]))
        }
        let clampedDx = max(minDx, min(maxDx, dx))
        let clampedDy = max(minDy, min(maxDy, dy))
        for i in targets {
            elements[i].box[0] += clampedDx
            elements[i].box[1] += clampedDy
        }
    }

    mutating func alignElements(ids: Set<String>, alignment: VisualAlignment) {
        let targets = elements.indices.filter { ids.contains(elements[$0].id) && elements[$0].box.count == 4 }
        guard targets.count >= 2 else { return }
        let boxes = targets.map { elements[$0].box }
        let minX = boxes.map { $0[0] }.min()!
        let maxX = boxes.map { $0[0] + $0[2] }.max()!
        let midX = (minX + maxX) / 2
        let minY = boxes.map { $0[1] }.min()!
        let maxY = boxes.map { $0[1] + $0[3] }.max()!
        let midY = (minY + maxY) / 2
        for i in targets {
            var b = elements[i].box
            switch alignment {
            case .left: b[0] = minX
            case .centerX: b[0] = Self.snap(midX - b[2] / 2)
            case .right: b[0] = maxX - b[2]
            case .top: b[1] = minY
            case .centerY: b[1] = Self.snap(midY - b[3] / 2)
            case .bottom: b[1] = maxY - b[3]
            }
            elements[i].box = Self.clampedBox(b)
        }
    }

    mutating func distributeElements(ids: Set<String>, axis: VisualAxis) {
        let targets = elements.indices.filter { ids.contains(elements[$0].id) && elements[$0].box.count == 4 }
        guard targets.count >= 3 else { return }
        let sorted = targets.sorted {
            let a = elements[$0].box, b = elements[$1].box
            return axis == .horizontal ? (a[0], a[1]) < (b[0], b[1]) : (a[1], a[0]) < (b[1], b[0])
        }
        let first = elements[sorted.first!].box
        let last = elements[sorted.last!].box
        if axis == .horizontal {
            let totalWidth = sorted.reduce(0) { $0 + elements[$1].box[2] }
            let span = (last[0] + last[2]) - first[0]
            let gap = Double(span - totalWidth) / Double(sorted.count - 1)
            var cursor = Double(first[0]) + Double(first[2]) + gap
            for idx in sorted.dropFirst().dropLast() {
                var b = elements[idx].box
                b[0] = Self.snap(Int(cursor.rounded()))
                elements[idx].box = Self.clampedBox(b)
                cursor += Double(b[2]) + gap
            }
        } else {
            let totalHeight = sorted.reduce(0) { $0 + elements[$1].box[3] }
            let span = (last[1] + last[3]) - first[1]
            let gap = Double(span - totalHeight) / Double(sorted.count - 1)
            var cursor = Double(first[1]) + Double(first[3]) + gap
            for idx in sorted.dropFirst().dropLast() {
                var b = elements[idx].box
                b[1] = Self.snap(Int(cursor.rounded()))
                elements[idx].box = Self.clampedBox(b)
                cursor += Double(b[3]) + gap
            }
        }
    }

    @discardableResult
    mutating func duplicateElements(ids: Set<String>, offset: Int = 24) -> [String] {
        var created: [String] = []
        for item in elements where ids.contains(item.id) && item.box.count == 4 {
            var copy = item
            copy.id = "element-" + UUID().uuidString.prefix(8).lowercased()
            copy.role = nil
            copy.box = Self.clampedBox([item.box[0] + offset, item.box[1] + offset, item.box[2], item.box[3]])
            elements.append(copy)
            created.append(copy.id)
        }
        return created
    }
}

public enum VisualMenuCatalogCheck {
    public static func outOfSyncSummary(source: URL, summary: DiscSummary) -> String? {
        let catalogURL = source.appendingPathComponent("target-catalog.json")
        guard FileManager.default.fileExists(atPath: catalogURL.path),
              let data = try? Data(contentsOf: catalogURL),
              let rows = try? JSONDecoder().decode([VisualMenuSession.Target].self, from: data) else {
            return nil
        }
        let catalogByID = Dictionary(rows.map { ($0.id, $0.label) }, uniquingKeysWith: { _, latest in latest })
        let catalogFilmIDs = Set(rows.map(\.id).filter { $0.hasPrefix("title:") })
        let summaryFilmIDs = Set(summary.films.map { "title:\($0.id)" })
        if catalogFilmIDs != summaryFilmIDs {
            return "Project films changed since this menu source was exported."
        }
        for film in summary.films {
            if let audioItems = film.audioItems {
                let prefix = "audio:\(film.id):"
                let catalogAudio = Set(rows.map(\.id).filter { $0.hasPrefix(prefix) })
                let summaryAudio = Set(audioItems.map { prefix + $0.id })
                if catalogAudio != summaryAudio {
                    return "Audio tracks changed in \(film.name) since this menu source was exported."
                }
                for track in audioItems {
                    if let label = catalogByID[prefix + track.id], streamLanguageChanged(label: label, track: track) {
                        return "Audio track language changed in \(film.name) since this menu source was exported."
                    }
                }
            } else {
                let prefix = "audio:\(film.id):"
                if rows.filter({ $0.id.hasPrefix(prefix) }).count != film.audio {
                    return "Audio track count changed in \(film.name) since this menu source was exported."
                }
            }
            if let subtitleItems = film.subtitleItems {
                let prefix = "subtitle:\(film.id):"
                let offID = prefix + "off"
                let catalogSubs = Set(rows.map(\.id).filter { $0.hasPrefix(prefix) && $0 != offID })
                let summarySubs = Set(subtitleItems.map { prefix + $0.id })
                if catalogSubs != summarySubs {
                    return "Subtitle tracks changed in \(film.name) since this menu source was exported."
                }
                for track in subtitleItems {
                    if let label = catalogByID[prefix + track.id], streamLanguageChanged(label: label, track: track) {
                        return "Subtitle language changed in \(film.name) since this menu source was exported."
                    }
                }
            } else {
                let prefix = "subtitle:\(film.id):"
                if rows.filter({ $0.id.hasPrefix(prefix) && $0.id != prefix + "off" }).count != film.subtitles {
                    return "Subtitle count changed in \(film.name) since this menu source was exported."
                }
            }
            if let chapterItems = film.chapterItems {
                let prefix = "chapter:\(film.id):"
                let catalogCh = Set(rows.map(\.id).filter { $0.hasPrefix(prefix) })
                let summaryCh = Set(chapterItems.map { prefix + $0.id })
                if catalogCh != summaryCh {
                    return "Chapters changed in \(film.name) since this menu source was exported."
                }
            } else {
                let prefix = "chapter:\(film.id):"
                if rows.filter({ $0.id.hasPrefix(prefix) }).count != film.chapters {
                    return "Chapter count changed in \(film.name) since this menu source was exported."
                }
            }
        }
        return nil
    }

    private static func streamLanguageChanged(label: String, track: DiscSummary.Track) -> Bool {
        let parts = label.components(separatedBy: " · ")
        guard parts.count >= 4 else { return false }
        let catalogLang = parts[parts.count - 2].trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        let summaryLang = track.lang.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        return !summaryLang.isEmpty && catalogLang != summaryLang
    }
}
