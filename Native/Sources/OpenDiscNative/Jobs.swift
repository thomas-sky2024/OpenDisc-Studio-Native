// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI
import StudioCore

typealias StudioJob = StudioJobRecord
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
                        Text(job.name).lineLimit(1)
                        Text(job.timestamp.formatted(date: .omitted, time: .shortened)).foregroundStyle(.tertiary)
                        Spacer()
                        Text(job.state).foregroundStyle(job.state == "Failed" || job.state == "Interrupted" ? .orange : .secondary)
                        if job.state == "Queued" { Button("Remove") { studio.removeQueued(job.id) }.controlSize(.mini) }
                    }.font(.caption)
                }
                if !studio.priorJobs.isEmpty {
                    Text("Previous session").font(.caption2.weight(.semibold)).foregroundStyle(.secondary).padding(.top, 4)
                    ForEach(studio.priorJobs.suffix(5)) { job in
                        HStack {
                            Text(job.name).lineLimit(1)
                            Text(job.timestamp.formatted(date: .abbreviated, time: .shortened)).foregroundStyle(.tertiary)
                            Spacer()
                            Text(job.state).foregroundStyle(job.state == "Failed" || job.state == "Interrupted" ? .orange : .secondary)
                        }.font(.caption2)
                    }
                }
                HStack {
                    if studio.busy, studio.jobTask != nil {
                        Button("Cancel Current Job", role: .cancel) { studio.cancelCurrentJob() }.controlSize(.small)
                    }
                    Spacer()
                    if !studio.priorJobs.isEmpty || studio.jobs.contains(where: { $0.state != "Running" && $0.state != "Queued" }) {
                        Button("Clear History") { studio.clearFinishedJobs() }.controlSize(.small)
                    }
                }
            }.padding(.vertical, 8)
        }.padding(.horizontal, 12).padding(.bottom, 8)
    }
}
#endif
