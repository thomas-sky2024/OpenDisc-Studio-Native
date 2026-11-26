// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

/// Immutable on-disk project revisions. Undo never rewrites source or media.
public struct ProjectHistory: Sendable {
    public private(set) var revisions: [URL] = []
    public private(set) var index = 0
    public private(set) var saved: URL?
    public init() {}
    public var current: URL? { revisions.isEmpty ? nil : revisions[index] }
    public var undoURL: URL? { index > 0 ? revisions[index - 1] : nil }
    public var redoURL: URL? { index + 1 < revisions.count ? revisions[index + 1] : nil }
    public var isDirty: Bool { current != saved }
    public mutating func reset(_ url: URL) { revisions = [url]; index = 0; saved = url }
    public mutating func append(_ url: URL) {
        revisions = Array(revisions.prefix(index + 1)); revisions.append(url); index = revisions.count - 1
    }
    public mutating func undo() { if undoURL != nil { index -= 1 } }
    public mutating func redo() { if redoURL != nil { index += 1 } }
    public mutating func markSaved(_ url: URL) {
        guard !revisions.isEmpty else { reset(url); return }
        revisions[index] = url; saved = url
    }
}
