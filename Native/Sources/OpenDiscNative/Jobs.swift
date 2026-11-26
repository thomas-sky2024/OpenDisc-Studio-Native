// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI

struct StudioJob: Identifiable {
    let id: UUID
    let name: String
    var state: String
}
struct PendingStudioJob {
    let id: UUID
    let name: String
    let operation: @Sendable () async throws -> String
    let success: (String) -> Void
}

struct JobsView: View {
    @ObservedObject var studio: Studio
    var body: some View {
        DisclosureGroup("Jobs · \(studio.pendingJobs.count) queued") {
            VStack(alignment: .leading, spacing: 6) {
                ForEach(studio.jobs.suffix(8)) { job in
                    HStack {
                        Text(job.name).lineLimit(1); Spacer()
                        Text(job.state).foregroundStyle(.secondary)
                        if job.state == "Queued" { Button("Remove") { studio.removeQueued(job.id) }.controlSize(.mini) }
                    }.font(.caption)
                }
                if studio.busy, studio.jobTask != nil {
                    Button("Cancel Current Job", role: .cancel) { studio.cancelCurrentJob() }.controlSize(.small)
                }
            }.padding(.vertical, 8)
        }.padding(.horizontal, 12).padding(.bottom, 8)
    }
}
#endif
