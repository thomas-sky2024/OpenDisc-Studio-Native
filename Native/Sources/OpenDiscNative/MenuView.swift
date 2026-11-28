// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI
import AppKit
import StudioCore

struct VisualMenuPresentation: Identifiable {
    let id = UUID()
    let project: URL
    let source: URL?
    var recovery: VisualDraft? = nil
}

struct MenuView: View {
    @ObservedObject var s: Studio
    @State private var template = "concert"
    @State private var popup = false
    @State private var draft = false
    @State private var showSource = true
    @State private var visualRequest: VisualMenuPresentation?
    @State private var recoveryDrafts: [VisualDraft] = []
    @State private var recentVisualSources: [URL] = []
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Heading(title: "Script Menu", subtitle: "HTML · CSS · YAML  /  HDMV and Pop-up Menu")
            HStack {
                Button { presentVisual(source:nil) } label: { Label("New Visual…", systemImage: "rectangle.and.pencil.and.ellipsis") }
                    .disabled(s.project == nil || s.busy || s.dirty)
                Menu("Open Visual…") {
                    Button("Choose Source Folder…") {
                        if let folder=s.choose(directory:true).first { s.loadSource(folder);presentVisual(source:folder) }
                    }
                    if !recentVisualSources.isEmpty {
                        Divider()
                        ForEach(recentVisualSources,id:\.self) { folder in
                            Button(folder.lastPathComponent) { s.loadSource(folder);presentVisual(source:folder) }.help(folder.path)
                        }
                    }
                }.disabled(s.project == nil || s.busy || s.dirty)
                Button("Edit Visual…") { presentVisual(source:s.source) }
                    .disabled(s.project == nil || s.busy || s.dirty || s.source.map { !FileManager.default.fileExists(atPath: $0.appendingPathComponent("visual-design.json").path) } != false)
                Menu("Recover Design…") {
                    ForEach(recoveryDrafts) { draft in
                        Button((draft.source.map { URL(fileURLWithPath:$0).lastPathComponent } ?? "New design")+" · "+draft.updated.formatted(date:.abbreviated,time:.shortened)) {
                            let folder=draft.source.map { URL(fileURLWithPath:$0) }
                            if let folder { s.loadSource(folder) }
                            presentVisual(source:folder,recovery:draft)
                        }
                    }
                }.disabled(s.project == nil || s.busy || s.dirty || recoveryDrafts.isEmpty)
                Spacer()
                Button("AI Authoring Guide") { s.reveal(URL(fileURLWithPath: s.root).appendingPathComponent("script_menu/AGENTS.md")) }
            }
            if let source=s.source {
                HStack {
                    Label(source.path,systemImage:"folder").font(.caption).foregroundStyle(.secondary).lineLimit(1).truncationMode(.middle).textSelection(.enabled)
                    Button("Reveal Source") { s.reveal(source) }.font(.caption)
                }
            }
            if s.visualSourceNeedsExport {
                HStack {
                    Label("Newer visual draft saved on this Mac. Export Source before building.",systemImage:"doc.badge.clock").font(.callout)
                    Spacer();Button("Resume Draft") { presentVisual(source:s.visualDraftOrigin) }
                }.padding(8).background(.quaternary)
            }
            HStack {
                Picker("Template", selection: $template) { ForEach(["concert", "cinema", "minimal"], id: \.self) { Text($0.capitalized).tag($0) } }.frame(width: 190)
                Toggle("Pop-up", isOn: $popup)
                Button("New Code…") { if let u = s.saveURL("ConcertMenu") { s.run(.initMenu(u, template, popup), name: "Create template") { _ in s.loadSource(u) } } }
                Button("Open Source…") { if let u = s.choose(directory: true).first { s.loadSource(u) } }
                Spacer()
            }.disabled(s.busy)
            HStack {
                Button { s.saveCode() } label: { Label("Save Source", systemImage: "square.and.arrow.down") }.disabled(!s.dirty)
                Button("Validate") { if let source = s.source { s.run(.validateMenu(source), name: "Validate manifest") } }.disabled(s.source == nil || s.dirty || s.visualSourceNeedsExport)
                Spacer()
                Toggle("Show Source", isOn: $showSource).toggleStyle(.checkbox)
                    .help("Hide the source editor to give the menu preview more space")
                Button("Build + Test…") {
                    if let project = s.project, let source = s.source, let output = s.saveURL("CompiledMenu-\(UUID().uuidString.prefix(6))") {
                        s.run(.buildMenu(source, project, output), name: "Compile HDMV") { _ in s.loadBuild(output) }
                    }
                }.buttonStyle(.borderedProminent).disabled(s.project == nil || s.source == nil || s.dirty || s.visualSourceNeedsExport)
            }.disabled(s.busy)
            HSplitView {
                if showSource {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("SOURCE · \(s.files.count) FILES").font(.caption.weight(.semibold)).foregroundStyle(.secondary)
                        VSplitView {
                            List(s.files, id: \.self) { file in
                                Button { s.openFile(file) } label: {
                                    Label(file.path.replacingOccurrences(of: (s.source?.path ?? "") + "/", with: ""), systemImage: "doc.text")
                                        .lineLimit(1).truncationMode(.middle)
                                        .foregroundStyle(s.selectedFile == file ? Color.accentColor : Color.primary)
                                }.buttonStyle(.plain).disabled(s.dirty || s.busy)
                            }.scrollIndicators(.visible).frame(minHeight: 50, idealHeight: 130, maxHeight: 220)
                                .accessibilityLabel("Menu source files")
                            SourceEditor(text: Binding(get: { s.code }, set: { s.code = $0; s.dirty = true }), file: s.selectedFile, editable: s.selectedFile != nil && !s.busy && !s.visualSourceNeedsExport)
                                .frame(minHeight: 50)
                        }
                        Text("\(s.code.split(separator: "\n", omittingEmptySubsequences: false).count) lines · \(s.dirty ? "Unsaved" : "Saved") · ⌘F Find")
                            .font(.caption2).foregroundStyle(.secondary)
                    }.frame(minWidth: 230, idealWidth: 300, maxWidth: 520)
                }
                VStack(alignment: .leading, spacing: 12) {
                    ScrollView(.vertical) {
                        VStack(alignment: .leading, spacing: 12) {
                            Toggle("Inline HTML draft", isOn: $draft).disabled(s.selectedFile?.pathExtension != "html")
                            if draft && s.selectedFile?.pathExtension == "html" {
                                DraftWebView(html: s.code).frame(height: 300)
                                Text("Inline-only draft. Build to expand templates, CSS and local assets.").font(.caption).foregroundStyle(.secondary)
                            } else {
                                Picker("Preview page", selection: $s.preview) {
                                    Text("None").tag(URL?.none)
                                    ForEach(s.previews, id: \.self) { url in
                                        Text(url.path.replacingOccurrences(of: (s.build?.path ?? "") + "/", with: ""))
                                            .tag(Optional(url))
                                    }
                                }
                                if let preview = s.preview, let image = NSImage(contentsOf: preview) {
                                    CompiledCanvas(image: image, preview: preview, root: s.build, page: s.compiledModel?.page(for: preview), canEdit: !s.dirty && !s.busy && !s.visualSourceNeedsExport,
                                        apply: { page, button, box in s.applyGeometry(page, button: button, box: box) }, activate: { s.activateMenuAction($0) }).id(preview)
                                } else {
                                    ContentUnavailableView("Build your menu", systemImage: "rectangle.on.rectangle", description: Text("Build + Test renders templates and assets through the canonical compiler."))
                                        .frame(minHeight: 220)
                                }
                            }
                        }.frame(maxWidth: .infinity, alignment: .leading).padding(.trailing, 12).padding(.bottom, 12)
                    }.scrollIndicators(.visible)
                        .accessibilityIdentifier("menu-preview-scroll")
                    Divider()
                    ViewThatFits(in: .horizontal) {
                        HStack { buildControls }
                        VStack(alignment: .leading) { buildControls }
                    }.disabled(s.build == nil || s.busy || s.visualSourceNeedsExport)
                }.padding(.leading, showSource ? 12 : 0).frame(minWidth: 300, maxWidth: .infinity)
            }.frame(maxHeight: .infinity)
            Text("HTML/CSS/YAML is authoritative. Canvas changes update source and require a rebuild. BD-J runtime and CSS animation are not implemented.")
                .font(.caption).foregroundStyle(.secondary)
        }.padding(24)
            .sheet(item:$visualRequest,onDismiss:{ Task { await refreshRecovery() } }) { request in
                VisualMenuDesigner(studio:s,project:request.project,source:request.source,initialRecovery:request.recovery).id(request.id)
            }
            .task(id:s.project) { await refreshRecovery() }
            .task(id:s.source) { await refreshRecovery() }
    }
    private func presentVisual(source:URL?,recovery:VisualDraft? = nil) {
        guard let project=s.project else { return }
        visualRequest=VisualMenuPresentation(project:project,source:source,recovery:recovery)
    }
    private func refreshRecovery() async {
        recentVisualSources=(UserDefaults.standard.stringArray(forKey:"native.visual.sources") ?? []).map { URL(fileURLWithPath:$0) }
            .filter { FileManager.default.fileExists(atPath:$0.appendingPathComponent("visual-design.json").path) }
        guard let project=s.project else { recoveryDrafts=[];return }
        let records=await VisualDraftStore.shared.recoverable(project:project,filmIDs:s.summary.map { Set($0.films.map(\.id)) })
        if s.project == project { recoveryDrafts=records }
    }
    @ViewBuilder private var buildControls: some View {
        Button("Test") { if let p = s.compiled { s.run(.testMenu(p), name: "Test compiled menu") } }
        Button("Verify") { if let b = s.build { s.run(.verifyMenu(b), name: "Verify assets") } }
        Button("Reveal") { s.reveal(s.build) }
        Button("Open Compiled") { if let p = s.compiled { s.openProject(p) } }
    }
}
#endif
