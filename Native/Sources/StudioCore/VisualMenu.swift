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
