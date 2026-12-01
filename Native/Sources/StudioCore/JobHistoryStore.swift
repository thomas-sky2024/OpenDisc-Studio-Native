// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation

public struct StudioJobRecord: Codable, Identifiable, Equatable, Sendable {
    public let id: UUID
    public let name: String
    public var state: String
    public let timestamp: Date
    public var detail: String?

    public init(id: UUID = UUID(), name: String, state: String, timestamp: Date = Date(), detail: String? = nil) {
        self.id = id
        self.name = name
        self.state = state
        self.timestamp = timestamp
        self.detail = detail
    }
}

public final class JobHistoryStore: @unchecked Sendable {
    public static let shared = JobHistoryStore()
    public let fileURL: URL

    public init(fileURL: URL? = nil) {
        if let fileURL {
            self.fileURL = fileURL
        } else {
            let support = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first
                ?? FileManager.default.temporaryDirectory
            self.fileURL = support.appendingPathComponent("OpenDisc Studio Native/job-history.json")
        }
    }

    public func load() -> [StudioJobRecord] {
        guard let data = try? Data(contentsOf: fileURL),
              var items = try? JSONDecoder().decode([StudioJobRecord].self, from: data) else {
            return []
        }
        for i in items.indices where items[i].state == "Running" || items[i].state == "Queued" {
            items[i].state = "Interrupted"
        }
        return Array(items.suffix(50))
    }

    public func save(_ records: [StudioJobRecord]) {
        let trimmed = Array(records.suffix(50))
        let dir = fileURL.deletingLastPathComponent()
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])
        if let data = try? JSONEncoder().encode(trimmed) {
            try? data.write(to: fileURL, options: .atomic)
        }
    }
}
