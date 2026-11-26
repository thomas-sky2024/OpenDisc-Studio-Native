// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI
import StudioCore

private struct MarkerSettings: Encodable, Equatable {
    var path = ""
    var fps = ""
    var start = ""
    var mode = "auto"
    var digest: String?
    var selected: [Int]?
}

private struct MarkerPreview: Decodable {
    struct Row: Decodable, Identifiable {
        let id: Int
        let source: String
        let time: String?
        let name: String
        let status: String
        let eligible: Bool
    }
    let digest: String
    let counting: String
    let durationKnown: Bool
    let rows: [Row]
}

struct MarkerImportView: View {
    @ObservedObject var studio: Studio
    let project: URL
    let title: DiscSummary.Film
    @Environment(\.dismiss) private var dismiss
    @State private var settings = MarkerSettings()
    @State private var preview: MarkerPreview?
    @State private var selected: Set<Int> = []
    @State private var pending = false
    @State private var error: String?

    private let rates = ["23.976", "24", "25", "29.97", "30", "50", "59.94", "60"]

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            VStack(alignment: .leading, spacing: 4) {
                Text("Import Resolve Markers").font(.title2.weight(.semibold))
                Text(title.name).foregroundStyle(.secondary).lineLimit(1)
            }
            VStack(alignment: .leading, spacing: 8) {
                HStack {
                    Button("Choose EDL…") {
                        if let url = studio.choose(ext: "edl", message: "Choose an EDL exported with Timeline Markers to EDL").first {
                            settings.path = url.path
                        }
                    }
                    Text(settings.path.isEmpty ? "Timeline Markers to EDL" : URL(fileURLWithPath: settings.path).lastPathComponent)
                        .foregroundStyle(.secondary).lineLimit(1).truncationMode(.middle)
                }
                HStack(spacing: 16) {
                    Picker("Resolve FPS", selection: $settings.fps) {
                        Text("Select").tag("")
                        ForEach(rates, id: \.self) { Text($0).tag($0) }
                    }.fixedSize()
                    LabeledContent("Media start") {
                        TextField("Media start", text: $settings.start, prompt: Text("01:00:00:00"))
                            .labelsHidden().font(.body.monospacedDigit()).frame(width: 118)
                    }.help("Resolve timecode of the first frame of the exported video")
                    Picker("Counting", selection: $settings.mode) {
                        Text("Auto").tag("auto")
                        Text("Drop-frame").tag("df")
                        Text("Non-drop-frame").tag("ndf")
                    }.fixedSize()
                }
                Text("Enter the Resolve timecode of the first frame in your exported video. Auto reads the EDL header or semicolon notation.")
                    .font(.caption).foregroundStyle(.secondary)
            }.disabled(pending)

            if let preview {
                Table(preview.rows) {
                    TableColumn("Import") { row in
                        Toggle(isOn: Binding(get: { selected.contains(row.id) }, set: { include in
                            if include { selected.insert(row.id) } else { selected.remove(row.id) }
                        })) { Text("Import \(row.name.isEmpty ? row.source : row.name)") }
                            .toggleStyle(.checkbox).labelsHidden().disabled(!row.eligible)
                    }.width(48)
                    TableColumn("Chapter name") { row in Text(row.name.isEmpty ? "Unnamed marker" : row.name).help(row.name) }
                    TableColumn("Source") { Text($0.source).monospacedDigit() }.width(100)
                    TableColumn("In title") { Text($0.time ?? "—").monospacedDigit() }.width(105)
                    TableColumn("Status", value: \.status).width(min: 130, ideal: 160)
                }
                HStack {
                    Text("\(selected.count) selected · \(preview.counting)")
                    Spacer()
                    if !preview.durationKnown { Text("Title duration unavailable") }
                }.font(.caption).foregroundStyle(.secondary)
            } else {
                ContentUnavailableView("Preview chapter positions", systemImage: "list.bullet.rectangle",
                                       description: Text("Review the names and offsets before importing."))
                    .frame(maxHeight: .infinity)
            }
            if let error { Text(error).font(.callout).foregroundStyle(.red).textSelection(.enabled) }
            Divider()
            HStack {
                Button("Cancel") { dismiss() }.keyboardShortcut(.cancelAction)
                Spacer()
                if pending { ProgressView().controlSize(.small) }
                Button("Preview") { Task { await loadPreview() } }
                    .disabled(pending || settings.path.isEmpty || settings.fps.isEmpty || settings.start.isEmpty)
                Button("Import Chapters") { apply() }.buttonStyle(.borderedProminent)
                    .disabled(pending || studio.busy || studio.project != project || selected.isEmpty)
            }
        }
        .padding(24).frame(width: 790, height: 510)
        .onAppear {
            let aliases = ["24000/1001": "23.976", "30000/1001": "29.97", "60000/1001": "59.94"]
            let source = title.frameRate ?? ""
            let rate = aliases[source] ?? source.replacingOccurrences(of: "/1$", with: "", options: .regularExpression)
            settings.fps = rates.contains(rate) ? rate : ""
        }
        .onChange(of: settings) { _, _ in preview = nil; selected = []; error = nil }
    }

    private func json(_ value: MarkerSettings) throws -> String {
        String(decoding: try JSONEncoder().encode(value), as: UTF8.self)
    }

    private func loadPreview() async {
        guard !pending else { return }
        pending = true
        preview = nil
        selected = []
        error = nil
        defer { pending = false }
        do {
            let engine = Engine(.init(root: URL(fileURLWithPath: studio.root), python: URL(fileURLWithPath: studio.python)))
            let result = try await engine.run(.previewMarkers(project, title.id, json(settings)))
            let decoded = try JSONDecoder().decode(MarkerPreview.self, from: Data(result.output.utf8))
            preview = decoded
            selected = Set(decoded.rows.filter(\.eligible).map(\.id))
        } catch {
            self.error = error.localizedDescription
        }
    }

    private func apply() {
        guard let preview, studio.project == project, !studio.busy else { return }
        var request = settings
        request.digest = preview.digest
        request.selected = selected.sorted()
        do {
            studio.editCopy("import-markers", film: title.id, value: try json(request))
            dismiss()
        } catch {
            self.error = error.localizedDescription
        }
    }
}
#endif
