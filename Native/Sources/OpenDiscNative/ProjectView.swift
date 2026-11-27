// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI
import AppKit
import AVKit
import StudioCore

struct ProjectView: View {
    @ObservedObject var s: Studio
    @State private var selected: String?
    @State private var name = ""
    @State private var chapterTime = "00:00:00.000"
    @State private var chapterName = ""
    @State private var language = "und"
    @State private var itemKind = "audio"
    @State private var selectedItem: String?
    @State private var subtitleTrack: DiscSummary.Track?
    @State private var markerTitle: DiscSummary.Film?
    @StateObject private var playback = SourcePlayback()

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack(alignment: .top) {
                Heading(title: s.summary?.name ?? "Disc project", subtitle: s.history.isDirty ? "Unsaved changes · original project retained" : "Build your title library, then design the disc menu.")
                if s.project != nil {
                    Button { s.saveProjectCopy() } label: { Label("Save Copy…", systemImage: "square.and.arrow.down") }
                        .disabled(s.busy)
                }
            }
            ViewThatFits(in: .horizontal) {
                HStack { creationControls; Spacer(); historyControls }
                VStack(alignment: .leading, spacing: 8) { creationControls; historyControls }
            }.disabled(s.busy)
            if let p = s.summary {
                HStack {
                    Label(p.profile.uppercased(), systemImage: "opticaldisc")
                    Text("\(p.films.count) titles · \(p.menus.count) menus")
                    Spacer()
                    Text("Stream copy").foregroundStyle(.secondary)
                }.font(.caption).foregroundStyle(.secondary)
                HSplitView {
                    VStack(alignment: .leading, spacing: 8) {
                        Table(p.films, selection: $selected) {
                            TableColumn("Title") { f in
                                HStack(spacing: 8) {
                                    Image(systemName: p.start == f.id ? "play.circle.fill" : "film").foregroundStyle(.secondary)
                                    Text(f.name).lineLimit(1)
                                }.draggable(f.id)
                                    .dropDestination(for: String.self) { ids, _ in
                                        guard let id = ids.first, p.films.contains(where: { $0.id == id }), let index = p.films.firstIndex(where: { $0.id == f.id }), !s.busy else { return false }
                                        s.editCopy("move-title", film: id, value: String(index)); return true
                                    }
                            }.width(min: 140, ideal: 240)
                            TableColumn("Audio") { Text("\($0.audio)").monospacedDigit() }.width(48)
                            TableColumn("Subs") { Text("\($0.subtitles)").monospacedDigit() }.width(44)
                            TableColumn("Ch.") { Text("\($0.chapters)").monospacedDigit() }.width(36)
                        }.accessibilityLabel("Disc titles")
                        HStack {
                            Button { if let u = s.choose(extensions: ["264", "h264", "avc"]).first { s.editCopy("add-title", film: "", value: u.path) } } label: { Label("Add AVC…", systemImage: "plus") }
                            Spacer()
                            Button { move(-1) } label: { Image(systemName: "arrow.up") }.help("Move title up").disabled(!canMove(-1))
                            Button { move(1) } label: { Image(systemName: "arrow.down") }.help("Move title down").disabled(!canMove(1))
                            Button(role: .destructive) { if let selected { s.editCopy("delete-title", film: selected, value: "") } } label: { Image(systemName: "trash") }.help("Remove title from project").disabled(selected == nil)
                        }.disabled(s.busy)
                        if !p.menus.isEmpty {
                            Divider()
                            Text("MENU PAGES").font(.caption.weight(.semibold)).foregroundStyle(.secondary)
                            List(p.menus) { m in HStack { Label(m.name, systemImage: "rectangle.on.rectangle"); Spacer(); Text("\(m.buttons)").foregroundStyle(.secondary) } }
                                .frame(minHeight: 56, maxHeight: 120)
                        }
                        Text("Drag a title onto another row to reorder. Drop an AVC file here to add it.")
                            .font(.caption).foregroundStyle(.secondary)
                    }.frame(minWidth: 330)
                    ScrollView {
                        VStack(alignment: .leading, spacing: 16) {
                            if let f = p.films.first(where: { $0.id == selected }) {
                                inspector(f, p)
                            } else {
                                ContentUnavailableView("Select a title", systemImage: "sidebar.right", description: Text("Inspect streams, chapters and navigation."))
                            }
                            Divider()
                            HStack {
                                Text("SOURCE PREVIEW").font(.caption.weight(.semibold)).foregroundStyle(.secondary)
                                Spacer()
                                Button("Choose…") {
                                    if let u = s.choose().first { Task { await playback.load(u) } }
                                }
                            }
                            if let player = playback.player {
                                VideoPlayer(player: player).frame(height: 180)
                                HStack { Text(playback.message).font(.caption).lineLimit(1); Spacer(); Button("Close") { playback.stop() } }
                            } else {
                                Text(playback.message).font(.caption).foregroundStyle(.secondary)
                            }
                            Text("AVFoundation source preview. Raw AVC and unsupported codecs require a compatible preview file.")
                                .font(.caption).foregroundStyle(.secondary)
                        }.padding(.leading, 16).padding(.vertical, 8)
                    }.frame(minWidth: 280, idealWidth: 340)
                }
            } else {
                ContentUnavailableView("Your disc starts here", systemImage: "opticaldisc", description: Text("Open a .bdproj, start an empty project, or import pre-encoded media."))
            }
        }.padding(24)
            .dropDestination(for: URL.self) { urls, _ in
                guard !s.busy, urls.count == 1, let u = urls.first else { return false }
                if u.pathExtension.lowercased() == "bdproj" { s.openProject(u); return true }
                if ["264", "h264", "avc"].contains(u.pathExtension.lowercased()), s.project != nil {
                    s.editCopy("add-title", film: "", value: u.path); return true
                }
                s.status = "Use Import Containers for MP4/MOV/MKV, or drop one AVC title into an open project."; return false
            }
            .onChange(of: selected) { _, _ in syncSelection() }
            .onChange(of: s.project) { _, _ in
                if s.summary?.films.contains(where: { $0.id == selected }) != true { selected = s.summary?.films.first?.id }
                syncSelection()
            }
            .onAppear { if selected == nil { selected = s.summary?.films.first?.id }; syncSelection() }
            .onDisappear { playback.stop() }
            .sheet(item: $subtitleTrack) { track in
                if let project = s.project, let title = s.summary?.films.first(where: { $0.id == selected }) {
                    SubtitleStyleView(studio: s, project: project, title: title, track: track)
                }
            }
            .sheet(item: $markerTitle) { title in
                if let project = s.project {
                    MarkerImportView(studio: s, project: project, title: title)
                }
            }
    }
    private var creationControls: some View {
        HStack {
            Button { s.openProjectDialog() } label: { Label("Open Project…", systemImage: "folder") }
                .help("Open an existing Blu-ray project (.bdproj)")
            Button { s.newProject(cd: false, blank: true) } label: { Label("New Empty…", systemImage: "doc.badge.plus") }
            Menu {
                Button("AVC Elementary Streams…") { s.newProject(cd: false) }
                Button("Containers · Stream Copy…") { s.newProject(cd: false, containers: true) }
                Divider()
                Button("Inspect Media…") { if let u = s.choose().first { s.run(.inspectMedia(u), name: "Inspect media") } }
            } label: { Label("Import Media", systemImage: "square.and.arrow.down") }.menuStyle(.borderlessButton)
                .fixedSize().padding(.horizontal, 8)
        }
    }
    private var historyControls: some View {
        ControlGroup {
            Button { s.undoProject() } label: { Label("Undo", systemImage: "arrow.uturn.backward") }.disabled(s.history.undoURL == nil)
            Button { s.undoProject(true) } label: { Label("Redo", systemImage: "arrow.uturn.forward") }.disabled(s.history.redoURL == nil)
        }.fixedSize()
    }
    @ViewBuilder private func inspector(_ f: DiscSummary.Film, _ p: DiscSummary) -> some View {
        Text("TITLE INSPECTOR").font(.caption.weight(.semibold)).foregroundStyle(.secondary)
        TextField("Title name", text: $name).textFieldStyle(.roundedBorder)
        HStack {
            Button("Apply Name") { s.editCopy("rename", film: f.id, value: name) }.disabled(s.busy || name.trimmingCharacters(in: .whitespaces).isEmpty || name == f.name)
            Spacer()
            Button("Set First Play") { s.editCopy("start", film: f.id, value: f.id) }.disabled(s.busy || p.start == f.id)
        }
        if let video = f.video { Text(video).font(.caption.monospaced()).foregroundStyle(.secondary).textSelection(.enabled).lineLimit(3) }
        Picker("After playback", selection: Binding(get: { f.end ?? "" }, set: { s.editCopy("end", film: f.id, value: $0) })) {
            Text("Return to main menu").tag("")
            ForEach(p.films) { Text($0.name).tag($0.id) }
            ForEach(p.menus) { Text($0.name).tag($0.id) }
        }.disabled(s.busy)
        Divider()
        Picker("Streams", selection: $itemKind) {
            Text("Audio").tag("audio"); Text("Subtitles").tag("subtitle"); Text("Chapters").tag("chapter")
        }.pickerStyle(.segmented).onChange(of: itemKind) { _, _ in selectedItem = nil }
        if itemKind == "chapter" {
            Button { markerTitle = f } label: { Label("Import Resolve Markers…", systemImage: "list.bullet.rectangle") }
                .disabled(s.busy)
            List(f.chapterItems ?? [], selection: $selectedItem) { c in VStack(alignment: .leading) { Text(c.name ?? "Chapter"); Text(c.time).font(.caption.monospaced()).foregroundStyle(.secondary) }.tag(c.id) }
                .frame(height: 120)
            TextField("HH:MM:SS.mmm", text: $chapterTime).textFieldStyle(.roundedBorder)
            TextField("Chapter label (optional)", text: $chapterName).textFieldStyle(.roundedBorder)
            HStack {
                Button("Add") { s.editCopy("chapter", film: f.id, value: chapterTime) }
                Button("Update") {
                    guard let selectedItem else { return }
                    s.editCopy("edit-chapter", film: f.id, value: json(["id": selectedItem, "time": chapterTime, "name": chapterName]))
                }.disabled(selectedItem == nil)
                Spacer(); removeItem(f)
            }.disabled(s.busy)
            if itemKind == "subtitle" {
                Button("Format & PGS Preview…") {
                    subtitleTrack = f.subtitleItems?.first(where: { $0.id == selectedItem })
                }.disabled(s.busy || f.subtitleItems?.first(where: { $0.id == selectedItem })?.path.lowercased().hasSuffix(".srt") != true)
                Text("Select an SRT track to format. SUP tracks keep their existing appearance.")
                    .font(.caption).foregroundStyle(.secondary)
            }
        } else {
            List(itemKind == "audio" ? f.audioItems ?? [] : f.subtitleItems ?? [], selection: $selectedItem) { t in
                VStack(alignment: .leading, spacing: 4) { Text(URL(fileURLWithPath: t.path).lastPathComponent).lineLimit(1); Text(t.lang.uppercased()).font(.caption).foregroundStyle(.secondary) }.tag(t.id)
            }.frame(height: 120)
            HStack {
                TextField("Language · ISO 639-2", text: $language).textFieldStyle(.roundedBorder)
                Button("Apply") { itemOperation("item-language", film: f) }.disabled(selectedItem == nil)
            }.disabled(s.busy)
            HStack {
                Button("Attach…") { if let u = s.choose().first { s.editCopy(itemKind, film: f.id, value: u.path, lang: language) } }
                Button { itemOperation("move-item", film: f, delta: -1) } label: { Image(systemName: "arrow.up") }.disabled(selectedItem == nil)
                Button { itemOperation("move-item", film: f, delta: 1) } label: { Image(systemName: "arrow.down") }.disabled(selectedItem == nil)
                Spacer(); removeItem(f)
            }.disabled(s.busy)
            if itemKind == "subtitle" {
                Button("Format & PGS Preview…") {
                    subtitleTrack = f.subtitleItems?.first(where: { $0.id == selectedItem })
                }.disabled(s.busy || f.subtitleItems?.first(where: { $0.id == selectedItem })?.path.lowercased().hasSuffix(".srt") != true)
                Text("Select an SRT track to format. SUP tracks keep their existing appearance.")
                    .font(.caption).foregroundStyle(.secondary)
            }
        }
        Text("Changes stay in undo history until you save a project copy. Deleting an item removes project references; media files stay in place.").font(.caption).foregroundStyle(.secondary)
            .onChange(of: selectedItem) { _, id in
                if itemKind == "chapter", let c = f.chapterItems?.first(where: { $0.id == id }) { chapterTime = c.time; chapterName = c.name ?? "" }
                if let t = (itemKind == "audio" ? f.audioItems : f.subtitleItems)?.first(where: { $0.id == id }) { language = t.lang }
            }
    }
    private func removeItem(_ f: DiscSummary.Film) -> some View {
        Button(role: .destructive) { itemOperation("delete-item", film: f) } label: { Image(systemName: "trash") }.disabled(selectedItem == nil).help("Remove selected item")
    }
    private func itemOperation(_ operation: String, film: DiscSummary.Film, delta: Int? = nil) {
        guard let selectedItem else { return }
        var data: [String: Any] = ["id": selectedItem, "kind": itemKind]
        if let delta { data["delta"] = delta }
        s.editCopy(operation, film: film.id, value: json(data), lang: language)
    }
    private func json(_ data: [String: Any]) -> String { String(decoding: (try? JSONSerialization.data(withJSONObject: data)) ?? Data(), as: UTF8.self) }
    private func syncSelection() { if let f = s.summary?.films.first(where: { $0.id == selected }) { name = f.name }; selectedItem = nil }
    private func canMove(_ delta: Int) -> Bool {
        guard let films = s.summary?.films, let i = films.firstIndex(where: { $0.id == selected }) else { return false }
        return films.indices.contains(i + delta)
    }
    private func move(_ delta: Int) {
        guard let films = s.summary?.films, let selected, let i = films.firstIndex(where: { $0.id == selected }), canMove(delta) else { return }
        s.editCopy("move-title", film: selected, value: String(i + delta))
    }
}
#endif
