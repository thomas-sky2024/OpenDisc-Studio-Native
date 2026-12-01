// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI
import AppKit
import AVFoundation
import StudioCore

private struct SubtitleStyle: Codable, Equatable {
    var font = "noto"
    var font_size = 48
    var color = "#FFFFFF"
    var outline_size = 3
    var shadow_size = 0
    var bottom_margin = 70
    var alignment = "center"
    var offset_ms = 0
}

private struct SubtitlePreview: Decodable {
    struct Cue: Decodable, Identifiable {
        let id: Int
        let start: Double
        let end: Double
        let text: String
    }
    let style: SubtitleStyle
    let digest: String
    let cue: Int
    let image: String
    let cues: [Cue]
    let wrapped_count: Int?
    let overflow_cues: [Int]?
}

struct SubtitleStyleView: View {
    @ObservedObject var studio: Studio
    let project: URL
    let title: DiscSummary.Film
    let track: DiscSummary.Track
    @Environment(\.dismiss) private var dismiss
    @State private var style = SubtitleStyle()
    @State private var preview: SubtitlePreview?
    @State private var selectedCue = 0
    @State private var pending = false
    @State private var error: String?
    @State private var background = "dark"
    @State private var videoURL: URL?
    @State private var videoFrame: NSImage?
    @State private var showGuides = true

    private var current: Bool { preview?.style == style && preview?.cue == selectedCue }
    private var image: NSImage? {
        guard current, let encoded = preview?.image, let data = Data(base64Encoded: encoded) else { return nil }
        return NSImage(data: data)
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack(alignment: .top) {
                VStack(alignment: .leading, spacing: 4) {
                    Text("Subtitle Appearance").font(.title2.weight(.semibold))
                    Text("\(title.name) · \(track.lang.uppercased())").foregroundStyle(.secondary).lineLimit(1)
                    Text(URL(fileURLWithPath: track.path).lastPathComponent).font(.caption).foregroundStyle(.secondary).lineLimit(1)
                }
                Spacer()
                Text("1920 × 1080").font(.caption.monospacedDigit()).foregroundStyle(.secondary)
            }
            HStack(alignment: .top, spacing: 24) {
                controls.frame(width: 250)
                Divider()
                VStack(alignment: .leading, spacing: 12) {
                    HStack {
                        Text("PGS PREVIEW").font(.caption.weight(.semibold)).foregroundStyle(.secondary)
                        Spacer()
                        Picker("Background", selection: $background) {
                            Text("Dark").tag("dark"); Text("Light").tag("light"); Text("Video still").tag("video")
                        }.labelsHidden().frame(width: 145)
                        Button("Choose Video…") { chooseVideo() }
                    }
                    ZStack {
                        Rectangle().fill(background == "light" ? Color(white: 0.9) : Color(white: 0.08))
                        if background == "video", let videoFrame {
                            Image(nsImage: videoFrame).resizable().scaledToFit()
                        }
                        if let image {
                            Image(nsImage: image).resizable().scaledToFit()
                        } else {
                            Text(pending ? "Creating PGS preview…" : "Update preview to see these settings")
                                .font(.callout).foregroundStyle(background == "light" ? .black : .white)
                        }
                        if showGuides {
                            Rectangle().stroke(Color.orange.opacity(0.6), style: StrokeStyle(lineWidth: 1, dash: [5, 4]))
                                .scaleEffect(x: 0.9, y: 0.9)
                        }
                    }.aspectRatio(16/9, contentMode: .fit).accessibilityLabel("Decoded PGS subtitle preview")
                    HStack {
                        Toggle("Safe area", isOn: $showGuides).toggleStyle(.checkbox)
                        Spacer()
                        Text(current ? "Decoded from generated PGS" : "Preview needs updating")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                    cueSelector
                    if let preview {
                        let wrapped = preview.wrapped_count ?? 0
                        let overflow = preview.overflow_cues ?? []
                        if wrapped > 0 || !overflow.isEmpty {
                            HStack(spacing: 12) {
                                if wrapped > 0 {
                                    Label("\(wrapped) long cue(s) auto-wrapped to safe area", systemImage: "text.justify.left")
                                        .font(.caption).foregroundStyle(.secondary)
                                }
                                if !overflow.isEmpty {
                                    Label("\(overflow.count) cue(s) exceed vertical safe area", systemImage: "exclamationmark.triangle.fill")
                                        .font(.caption).foregroundStyle(.orange)
                                    Button("Inspect Cue #\(overflow[0] + 1)") {
                                        selectedCue = overflow[0]
                                        Task { await render() }
                                    }.controlSize(.small)
                                }
                            }
                        }
                    }
                    Text("The preview reads the generated PGS bitmap. Video stills are for reference; playback on a disc player remains unverified.")
                        .font(.caption).foregroundStyle(.secondary)
                }.frame(maxWidth: .infinity, alignment: .topLeading)
            }.disabled(pending)
            if let error { Text(error).foregroundStyle(.red).font(.callout).textSelection(.enabled).lineLimit(4) }
            Spacer(minLength: 0)
            Divider()
            HStack {
                Button("Cancel") { dismiss() }.keyboardShortcut(.cancelAction).disabled(pending)
                Text("Original SRT and video stay unchanged.").font(.caption).foregroundStyle(.secondary)
                Spacer()
                if pending { ProgressView().controlSize(.small) }
                Button("Update PGS Preview") { Task { await render() } }.disabled(pending)
                Button("Apply to Track") { apply() }.buttonStyle(.borderedProminent)
                    .disabled(pending || !current || studio.busy || studio.project != project)
            }
        }.padding(24).frame(width: 1000, height: 690)
            .task { await render(initial: true) }
    }

    private var controls: some View {
        Form {
            Section("Text") {
                Picker("Font", selection: $style.font) {
                    Text("Noto Sans").tag("noto"); Text("Liberation Sans").tag("liberation")
                }
                integer("Size (px)", value: $style.font_size, range: 20...100)
                TextField("Color (#RRGGBB)", text: $style.color).textFieldStyle(.roundedBorder)
                Picker("Alignment", selection: $style.alignment) {
                    Text("Center").tag("center"); Text("Left").tag("left")
                }
            }
            Section("Contrast") {
                integer("Black outline (px)", value: $style.outline_size, range: 0...8)
                integer("Black shadow (px)", value: $style.shadow_size, range: 0...8)
                Text("Set shadow to 0 to turn it off.").font(.caption).foregroundStyle(.secondary)
            }
            Section("Position & Timing") {
                integer("Bottom margin (px)", value: $style.bottom_margin, range: 54...400)
                integer("Offset (ms)", value: $style.offset_ms, range: -3_600_000...3_600_000)
                Text("Positive offset shows all cues later. Negative offset shows them earlier.")
                    .font(.caption).foregroundStyle(.secondary)
            }
            Button("White · Outline · Shadow") {
                style.color = "#FFFFFF"; style.outline_size = 3; style.shadow_size = 2
            }
        }.formStyle(.grouped)
    }

    private func integer(_ label: String, value: Binding<Int>, range: ClosedRange<Int>) -> some View {
        LabeledContent(label) {
            TextField(label, value: value, format: .number.grouping(.never))
                .labelsHidden().textFieldStyle(.roundedBorder).frame(width: 65)
            Stepper(label, value: value, in: range).labelsHidden()
        }
    }

    @ViewBuilder private var cueSelector: some View {
        if let preview {
            Picker("Subtitle cue", selection: $selectedCue) {
                ForEach(preview.cues) { cue in
                    Text("\(cue.id + 1) · \(timestamp(cue.start)) · \(cue.text.replacingOccurrences(of: "\n", with: " / ").prefix(70))").tag(cue.id)
                }
            }
            if let cue = preview.cues.first(where: { $0.id == selectedCue }) {
                Text("\(timestamp(cue.start)) → \(timestamp(cue.end))").font(.caption.monospacedDigit()).foregroundStyle(.secondary)
                Text(cue.text).font(.callout).lineLimit(4).textSelection(.enabled)
            }
        }
    }

    private func timestamp(_ seconds: Double) -> String {
        let ms = Int((seconds * 1000).rounded())
        return String(format: "%02d:%02d:%02d.%03d", ms / 3_600_000, (ms / 60_000) % 60, (ms / 1000) % 60, ms % 1000)
    }

    private func render(initial: Bool = false) async {
        guard !pending else { return }
        pending = true; error = nil
        defer { pending = false }
        do {
            struct Request: Encodable { let id: String; let cue: Int; let style: SubtitleStyle? }
            let request = Request(id: track.id, cue: selectedCue, style: initial ? nil : style)
            let value = String(decoding: try JSONEncoder().encode(request), as: UTF8.self)
            let engine = Engine(.init(root: URL(fileURLWithPath: studio.root), python: URL(fileURLWithPath: studio.python)))
            let result = try await engine.run(.previewSubtitle(project, title.id, value))
            let decoded = try JSONDecoder().decode(SubtitlePreview.self, from: Data(result.output.utf8))
            style = decoded.style
            preview = decoded
            if background == "video" { await loadVideoFrame() }
        } catch { self.error = error.localizedDescription }
    }

    private func chooseVideo() {
        if let url = studio.choose(extensions: ["mp4", "mov", "m4v"], message: "Choose a video with the same starting frame as this title").first {
            videoURL = url; background = "video"
            Task { await loadVideoFrame() }
        }
    }

    private func loadVideoFrame() async {
        guard let videoURL, let cue = preview?.cues.first(where: { $0.id == selectedCue }) else { return }
        videoFrame = nil
        do {
            let generator = AVAssetImageGenerator(asset: AVURLAsset(url: videoURL))
            generator.appliesPreferredTrackTransform = true
            generator.maximumSize = CGSize(width: 1920, height: 1080)
            let result = try await generator.image(at: CMTime(seconds: cue.start, preferredTimescale: 600))
            videoFrame = NSImage(cgImage: result.image, size: .zero)
        } catch { self.error = "Cannot read the video still: \(error.localizedDescription)" }
    }

    private func apply() {
        guard current, let preview, studio.project == project, !studio.busy else { return }
        do {
            struct Request: Encodable { let id: String; let style: SubtitleStyle; let digest: String }
            let value = String(decoding: try JSONEncoder().encode(Request(id: track.id, style: style, digest: preview.digest)), as: UTF8.self)
            studio.editCopy("subtitle-style", film: title.id, value: value)
            dismiss()
        } catch { self.error = error.localizedDescription }
    }
}
#endif
