// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI
import AppKit

struct MenuView: View {
    @ObservedObject var s: Studio
    @State private var template = "concert"
    @State private var popup = false
    @State private var draft = false
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Heading(title: "Script Menu", subtitle: "HTML · CSS · YAML  /  HDMV and Pop-up Menu")
            HStack {
                Picker("Template", selection: $template) { ForEach(["concert", "cinema", "minimal"], id: \.self) { Text($0.capitalized).tag($0) } }.frame(width: 190)
                Toggle("Pop-up", isOn: $popup)
                Button("New…") { if let u = s.saveURL("ConcertMenu") { s.run(.initMenu(u, template, popup), name: "Create template") { _ in s.loadSource(u) } } }
                Button("Open Source…") { if let u = s.choose(directory: true).first { s.loadSource(u) } }
                Spacer()
            }.disabled(s.busy)
            HStack {
                Button { s.saveCode() } label: { Label("Save Source", systemImage: "square.and.arrow.down") }.disabled(!s.dirty)
                Button("Validate") { if let source = s.source { s.run(.validateMenu(source), name: "Validate manifest") } }.disabled(s.source == nil || s.dirty)
                Spacer()
                Button("Build + Test…") {
                    if let project = s.project, let source = s.source, let output = s.saveURL("CompiledMenu-\(UUID().uuidString.prefix(6))") {
                        s.run(.buildMenu(source, project, output), name: "Compile HDMV") { _ in s.loadBuild(output) }
                    }
                }.buttonStyle(.borderedProminent).disabled(s.project == nil || s.source == nil || s.dirty)
            }.disabled(s.busy)
            HSplitView {
                VStack(alignment: .leading, spacing: 8) {
                    Text("SOURCE").font(.caption.weight(.semibold)).foregroundStyle(.secondary)
                    List(s.files, id: \.self) { file in
                        Button { s.openFile(file) } label: {
                            Label(file.path.replacingOccurrences(of: (s.source?.path ?? "") + "/", with: ""), systemImage: "doc.text")
                                .foregroundStyle(s.selectedFile == file ? Color.accentColor : Color.primary)
                        }.buttonStyle(.plain).disabled(s.dirty || s.busy)
                    }.frame(minHeight: 80, maxHeight: 130)
                    SourceEditor(text: Binding(get: { s.code }, set: { s.code = $0; s.dirty = true }), file: s.selectedFile, editable: s.selectedFile != nil && !s.busy)
                    Text("\(s.code.split(separator: "\n", omittingEmptySubsequences: false).count) lines · \(s.dirty ? "Unsaved" : "Saved") · ⌘F Find")
                        .font(.caption2).foregroundStyle(.secondary)
                }.frame(minWidth: 230, idealWidth: 340)
                VStack(alignment: .leading, spacing: 8) {
                    Toggle("Inline HTML draft", isOn: $draft).disabled(s.selectedFile?.pathExtension != "html")
                    if draft && s.selectedFile?.pathExtension == "html" {
                        DraftWebView(html: s.code)
                        Text("Inline-only draft. Build to expand templates, CSS and local assets.").font(.caption).foregroundStyle(.secondary)
                    } else {
                        Picker("Page", selection: $s.preview) {
                            Text("None").tag(URL?.none)
                            ForEach(s.previews, id: \.self) { url in Text(url.path.replacingOccurrences(of: (s.build?.path ?? "") + "/", with: "")).tag(Optional(url)) }
                        }.labelsHidden()
                        if let preview = s.preview, let image = NSImage(contentsOf: preview) {
                            CompiledCanvas(image: image, preview: preview, root: s.build, page: s.compiledModel?.page(for: preview), canEdit: !s.dirty && !s.busy,
                                apply: { page, button, box in s.applyGeometry(page, button: button, box: box) }, activate: { s.activateMenuAction($0) }).id(preview)
                        } else {
                            ContentUnavailableView("Build your menu", systemImage: "rectangle.on.rectangle", description: Text("Build + Test renders templates and assets through the canonical compiler."))
                        }
                    }
                    ViewThatFits(in: .horizontal) {
                        HStack { buildControls }
                        VStack(alignment: .leading) { buildControls }
                    }.disabled(s.build == nil || s.busy)
                }.padding(.leading, 12).frame(minWidth: 300)
            }
            Text("HTML/CSS/YAML is authoritative. Canvas changes update source and require a rebuild. BD-J runtime and CSS animation are not implemented.")
                .font(.caption).foregroundStyle(.secondary)
        }.padding(24)
    }
    @ViewBuilder private var buildControls: some View {
        Button("Test") { if let p = s.compiled { s.run(.testMenu(p), name: "Test compiled menu") } }
        Button("Verify") { if let b = s.build { s.run(.verifyMenu(b), name: "Verify assets") } }
        Button("Reveal") { s.reveal(s.build) }
        Button("Open Compiled") { if let p = s.compiled { s.openProject(p) } }
    }
}
#endif
