// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI
import AppKit
import StudioCore

struct AudioView: View {
    private struct TrackRow: Identifiable { let id: Int; let title: String }
    @ObservedObject var s: Studio
    private var project: AudioCDProject? { get { s.cdProject } nonmutating set { s.cdProject = newValue } }
    private var selected: Int? { get { s.cdSelection } nonmutating set { s.cdSelection = newValue } }
    @State private var format = "both"
    @State private var waveform: PCMOverview?
    private var overview: String { get { s.cdOverview } nonmutating set { s.cdOverview = newValue } }
    private var dirty: Bool { get { s.cdDirty } nonmutating set { s.cdDirty = newValue } }
    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Heading(title: "Audio CD", subtitle: "PCM mastering · 16-bit / 44.1 kHz / stereo")
            HStack {
                Button("Open Project…") { if allowSwitch(), let u = s.choose(ext: "cdproj").first { load(u) } }
                Button("New from WAV…") {
                    guard allowSwitch() else { return }
                    let files = s.choose(multiple: true, ext: "wav")
                    guard !files.isEmpty else { return }
                    var p = AudioCDProject(); p.tracks = files.map { AudioCDTrack(source: $0.path, title: $0.deletingPathExtension().lastPathComponent) }
                    s.cdHistory.reset()
                    project = p; selected = 0; dirty = true; s.cd = nil; overview = "Validate the layout before export."
                }
                Button("Save Copy…") {
                    guard let project, let u = s.saveURL(project.title+".cdproj") else { return }
                    do { try project.saveNew(u); s.cd = u; dirty = false } catch { s.log = error.localizedDescription; s.showLog = true }
                }.disabled(project == nil)
                Button("Undo") { s.undoCD(false) }.disabled(!s.cdHistory.canUndo)
                Button("Redo") { s.undoCD(true) }.disabled(!s.cdHistory.canRedo)
                Spacer()
                Picker("Format", selection: $format) { ForEach(["bin", "wav", "both"], id: \.self) { Text($0.uppercased()).tag($0) } }.frame(width: 170)
            }.disabled(s.busy)
            if let p = project {
                HStack {
                    TextField("Album", text: binding(\.title)).textFieldStyle(.roundedBorder)
                    TextField("Performer", text: binding(\.performer)).textFieldStyle(.roundedBorder)
                    TextField("Catalog / EAN", text: binding(\.catalog)).textFieldStyle(.roundedBorder)
                    Picker("Capacity", selection: binding(\.minutes)) { Text("74 min").tag(74); Text("80 min").tag(80) }.frame(width: 150)
                }.disabled(s.busy)
                HSplitView {
                    VStack(alignment: .leading, spacing: 8) {
                        Table(p.tracks.enumerated().map { TrackRow(id: $0.offset, title: $0.element.title.isEmpty ? URL(fileURLWithPath: $0.element.source).lastPathComponent : $0.element.title) }, selection: $s.cdSelection) {
                            TableColumn("#") { row in Text(String(format: "%02d", row.id+1)).monospacedDigit() }.width(28)
                            TableColumn("Track", value: \.title)
                        }
                        HStack {
                            Button { let urls = s.choose(multiple: true, ext: "wav"); project?.tracks += urls.map { AudioCDTrack(source: $0.path, title: $0.deletingPathExtension().lastPathComponent) }; dirty = true } label: { Image(systemName: "plus") }
                            Button { move(-1) } label: { Image(systemName: "arrow.up") }
                            Button { move(1) } label: { Image(systemName: "arrow.down") }
                            Spacer()
                            Button(role: .destructive) { if let selected, project?.tracks.indices.contains(selected) == true { project?.tracks.remove(at: selected); self.selected = nil; dirty = true } } label: { Image(systemName: "trash") }
                        }.disabled(s.busy)
                    }.frame(minWidth: 260)
                    ScrollView {
                        if let selected, p.tracks.indices.contains(selected) {
                            VStack(alignment: .leading, spacing: 12) {
                                Text("TRACK \(selected+1)").font(.caption.weight(.semibold)).foregroundStyle(.secondary)
                                Text(p.tracks[selected].source).font(.caption.monospaced()).textSelection(.enabled)
                                TextField("Title", text: track(\.title, at: selected))
                                TextField("Performer", text: track(\.performer, at: selected))
                                TextField("ISRC", text: track(\.isrc, at: selected))
                                TextField("Start sample frame", value: track(\.start, at: selected), format: .number)
                                TextField("End sample frame (blank = source end)", value: track(\.end, at: selected), format: .number)
                                TextField("Silent pregap (CD sectors)", value: track(\.silence_sectors, at: selected), format: .number)
                                TextField("Recorded INDEX 00 (CD sectors)", value: track(\.index00_sectors, at: selected), format: .number)
                                Toggle("Allow zero padding to next sector", isOn: track(\.pad, at: selected))
                                Button("Analyze Waveform") { waveform(p.tracks[selected].source) }
                                if let waveform { NativeWaveform(overview: waveform) }
                                Text("588 stereo sample frames per sector. Gaps and padding are explicit; source PCM is retained.").font(.caption).foregroundStyle(.secondary)
                            }.textFieldStyle(.roundedBorder).padding(.leading, 16).disabled(s.busy)
                        }
                    }.frame(minWidth: 280)
                }
                Text(overview).font(.caption.monospaced()).textSelection(.enabled)
                HStack {
                    Button("Validate Layout") { validate(p) }.disabled(s.busy)
                    Button("Export with Swift…") {
                        guard let parent = s.choose(directory: true).first else { return }
                        let mode = format
                        s.runNative(name: "Swift CD mastering", operation: {
                            try NativeAudioCD.export(p, parent: parent, mode: mode).path
                        }) { text in
                            let url = URL(fileURLWithPath: text); s.output = url
                            s.run(.verifyCD(url), name: "Independent S CD readback")
                        }
                    }.buttonStyle(.borderedProminent).disabled(s.busy)
                    Button("Verify with S…") { if let u = s.choose(directory: true).first { s.run(.verifyCD(u), name: "Independent CD readback") } }.disabled(s.busy)
                    Button("Reveal Output") { s.reveal(s.output) }.disabled(s.output == nil)
                    Spacer(); if dirty { Text("Unsaved layout").font(.caption).foregroundStyle(.secondary) }
                }
            } else {
                ContentUnavailableView("Arrange your album", systemImage: "waveform", description: Text("Open a .cdproj or choose PCM WAV files to set track ranges and pregaps."))
            }
        }.padding(24).onAppear { if project == nil, let cd = s.cd { load(cd) } }
            .onChange(of: selected) { _, _ in waveform = nil }
            .onChange(of: s.cdProject) { old, new in s.cdHistory.record(from: old, to: new) }
    }
    private func binding<T>(_ key: WritableKeyPath<AudioCDProject, T>) -> Binding<T> {
        Binding(get: { project![keyPath: key] }, set: { project?[keyPath: key] = $0; dirty = true })
    }
    private func track<T>(_ key: WritableKeyPath<AudioCDTrack, T>, at index: Int) -> Binding<T> {
        Binding(get: { project!.tracks[index][keyPath: key] }, set: { if project?.tracks.indices.contains(index) == true { project?.tracks[index][keyPath: key] = $0; dirty = true } })
    }
    private func load(_ url: URL) { do { s.cdHistory.reset(); project = try AudioCDProject.load(url); s.cd = url; dirty = false; selected = project?.tracks.isEmpty == false ? 0 : nil; overview = "Validate the layout before export." } catch { s.log = error.localizedDescription; s.showLog = true } }
    private func allowSwitch() -> Bool {
        guard dirty else { return true }
        let a = NSAlert(); a.messageText = "Keep editing this album?"; a.informativeText = "Save a copy to retain your layout changes."
        a.addButton(withTitle: "Keep Editing"); a.addButton(withTitle: "Discard Changes")
        return a.runModal() == .alertSecondButtonReturn
    }
    private func move(_ delta: Int) { guard let selected, let p = project, p.tracks.indices.contains(selected+delta) else { return }; project?.tracks.swapAt(selected, selected+delta); self.selected = selected+delta; dirty = true }
    private func validate(_ project: AudioCDProject) {
        s.runNative(name: "Validate CD layout", operation: {
            let layout = try NativeAudioCD.plan(project)
            return "\(layout.rows.count) tracks · \(layout.sectors) sectors · \(NativeAudioCD.time(layout.sectors))\n" + layout.warnings.joined(separator: "\n")
        }) { overview = $0 }
    }
    private func waveform(_ source: String) {
        waveform = nil
        s.runNative(name: "Analyze PCM waveform", operation: {
            String(decoding: try JSONEncoder().encode(NativePCM.analyze(URL(fileURLWithPath: source))), as: UTF8.self)
        }) { text in waveform = try? JSONDecoder().decode(PCMOverview.self, from: Data(text.utf8)) }
    }
}
#endif
