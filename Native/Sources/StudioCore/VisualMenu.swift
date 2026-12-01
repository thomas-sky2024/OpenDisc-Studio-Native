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
