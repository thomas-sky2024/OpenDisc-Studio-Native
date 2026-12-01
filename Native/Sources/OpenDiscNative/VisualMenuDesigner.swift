// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI
import AppKit
import StudioCore

func visualColor(_ hex: String) -> Color {
    guard hex.count == 7, let value = UInt32(hex.dropFirst(), radix: 16) else { return .gray }
    return Color(red: Double((value >> 16) & 255)/255, green: Double((value >> 8) & 255)/255, blue: Double(value & 255)/255)
}

private struct VisualColorField: View {
    let title: String
    @Binding var hex: String
    var body: some View {
        HStack {
            Text(title)
            Spacer()
            ColorPicker(title, selection: Binding(get: { visualColor(hex) }, set: { color in
                if let rgb = NSColor(color).usingColorSpace(.sRGB) {
                    hex = String(format: "#%02X%02X%02X", Int((rgb.redComponent*255).rounded()), Int((rgb.greenComponent*255).rounded()), Int((rgb.blueComponent*255).rounded()))
                }
            }), supportsOpacity: false).labelsHidden()
            TextField(title, text: $hex).labelsHidden().textFieldStyle(.roundedBorder).frame(width: 85)
        }
    }
}

struct VisualMenuDesigner: View {
    @ObservedObject var studio: Studio
    let project: URL
    let source: URL?
    var initialSession: VisualMenuSession? = nil
    var initialWorkspace = "connections"
    var initialRecovery: VisualDraft? = nil
    var draftStore: VisualDraftStore? = nil
    @Environment(\.dismiss) private var dismiss
    @State private var step = 0
    @State private var workspace = "connections"
    @State private var graphZoom = 0.65
    @State private var showUnusedAssets = false
    @State private var graphTarget: String?
    @State private var preset = "cinema"
    @State private var theme = "macos-dark"
    @State private var document: VisualMenuDocument?
    @State private var targets: [VisualMenuSession.Target] = []
    @State private var addedFilmIDs: [String] = []
    @State private var pageID = "main"
    @State private var elementID: String?
    @State private var selectedIDs: Set<String> = []
    @State private var previewState = "normal"
    @State private var guides = true
    @State private var pending = false
    @State private var error: String?
    @State private var history = VisualMenuHistory()
    @State private var baselineDocument: VisualMenuDocument?
    @State private var editGeneration = 0
    @State private var savedGeneration = 0
    @State private var savedAt: Date?
    @State private var lastSavedDraft: VisualDraft?
    @State private var draftSaving = false
    @State private var autosaveTask: Task<Void,Never>?
    @State private var recoveryChecked = false
    @State private var recoveryCandidate: VisualDraft?
    @State private var storedDocumentChange: VisualMenuDocument?
    private var recoveryStore: VisualDraftStore? { draftStore ?? (initialSession == nil ? .shared : nil) }
    private var draftProtected: Bool { recoveryStore == nil || document == nil || editGeneration == savedGeneration }
    private var needsExport: Bool { document != nil && document != baselineDocument }

    private var pageIndex: Int? { document?.pages.firstIndex { $0.id == pageID } }
    private var elementIndex: Int? {
        guard let pageIndex else { return nil }
        return document?.pages[pageIndex].elements.firstIndex { $0.id == elementID }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    Text("Visual Menu Designer").font(.title2.weight(.semibold))
                    Text(["1 · Choose a layout", "2 · Review pages & playback", "3 · Connect & design"][step]).foregroundStyle(.secondary)
                    if recoveryStore != nil {
                        Text(draftSaving ? "Saving design draft…" : draftProtected ? (savedAt.map { "Draft saved · "+$0.formatted(date:.omitted,time:.standard) } ?? "Source loaded · edits will autosave") : "Draft not saved yet")
                            .font(.caption).foregroundStyle(draftProtected ? Color.secondary : Color.orange)
                    }
                }
                Spacer()
                if step > 0 {
                    Button("Undo") { restore(redo: false) }.disabled(!history.canUndo || pending)
                    Button("Redo") { restore(redo: true) }.disabled(!history.canRedo || pending)
                }
                if step == 2 {
                    Picker("Workspace", selection: $workspace) {
                        Label("Connections",systemImage:"point.3.connected.trianglepath.dotted").tag("connections")
                        Label("Layout",systemImage:"rectangle.and.pencil.and.ellipsis").tag("layout")
                    }.pickerStyle(.segmented).frame(width:260)
                }
                Text("HDMV · 1920 × 1080").font(.caption).foregroundStyle(.secondary)
            }
            Divider()
            if !addedFilmIDs.isEmpty {
                HStack(alignment: .top) {
                    VStack(alignment: .leading, spacing: 4) {
                        Label("\(addedFilmIDs.count) new films added to playback order", systemImage: "film.stack")
                        Text("Connect new films to menu buttons in Connections, then Export Source before building.")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                    Spacer()
                    Button("Review Film Order") { step = 1 }
                }
            }
            Group {
                if !recoveryChecked && !pending && error != nil { recoveryOpeningPanel }
                else if recoveryCandidate != nil { recoveryPanel }
                else if source != nil && document == nil { sourceOpeningPanel }
                else if step == 0 { layoutStep }
                else if step == 1 { structureStep }
                else if workspace == "connections" { connectionStep }
                else { designStep }
            }.frame(maxWidth: .infinity, maxHeight: .infinity).disabled(pending)
            if let error { Text(error).font(.callout).foregroundStyle(.red).textSelection(.enabled).lineLimit(4) }
            Divider()
            HStack {
                Button("Save & Close") { Task { if await flushDraft() { dismiss() } } }.keyboardShortcut(.cancelAction).disabled(pending)
                if step > 0 { Button("Back") { step -= 1 }.disabled(pending) }
                Spacer()
                if pending { ProgressView().controlSize(.small) }
                if recoveryCandidate == nil && !(source != nil && document == nil) && step < 2 {
                    Button("Next") {
                        if step == 0 { Task { await load() } } else { step = 2 }
                    }.buttonStyle(.borderedProminent).disabled(pending || !recoveryChecked)
                } else if recoveryCandidate == nil && document != nil {
                    Button("Save Design") { Task { _ = await flushDraft() } }.disabled(draftSaving || pending)
                    Text("Draft stays on this Mac. Export Source creates new build files.").font(.caption).foregroundStyle(.secondary)
                    Button("Export Source…") { Task { await save() } }.buttonStyle(.borderedProminent)
                        .disabled(pending || studio.busy || studio.project != project)
                }
            }
        }.padding(24).frame(width: 1140, height: 720)
            .task {
                VisualMenuFonts.register(root: studio.root)
                workspace = initialWorkspace
                if let initialSession {
                    document = initialSession.document; targets = initialSession.targets
                    preset = initialSession.document.preset; theme = initialSession.document.theme ?? "cinema"
                    pageID = initialSession.document.main
                    let firstBtn = initialSession.document.pages.first(where: { $0.id == pageID })?.elements.first(where: { $0.kind == "button" })?.id
                    setSelection(firstBtn.map { [$0] } ?? [], primary: firstBtn)
                    if source != nil { baselineDocument = initialSession.document }
                    step = 2
                } else if source != nil { await load() }
                await checkRecovery()
            }
            .onAppear {
                studio.visualDesignerActive = true
                studio.visualDesignerUndo = { redo in restore(redo: redo) }
                studio.visualDesignerSave = { Task { _ = await flushDraft() } }
                studio.visualDesignerFlush = { await flushDraft() }
                studio.visualDesignerCanClose = {
                    if pending { return false }
                    if !draftProtected { Task { _ = await flushDraft() }; return false }
                    return true
                }
            }
            .onDisappear {
                autosaveTask?.cancel()
                studio.visualDesignerActive = false;studio.visualDesignerUndo = nil
                studio.visualDesignerSave = nil;studio.visualDesignerFlush = nil;studio.visualDesignerCanClose = nil
            }
            .interactiveDismissDisabled(!draftProtected || pending)
            .onChange(of: theme) { _, value in
                if step == 2, !pending, let document, (document.theme ?? "cinema") != value {
                    Task { await load(nextStep: 2) }
                }
            }
            .onChange(of: document) { old, new in
                history.record(from: old, to: new)
                if let new, !new.pages.contains(where: { $0.id == pageID }) { pageID = new.main }
                guard let new else { return }
                studio.visualSourceNeedsExport = needsExport;studio.visualDraftOrigin = source
                guard recoveryChecked,recoveryCandidate == nil else { return }
                if storedDocumentChange == new { storedDocumentChange = nil;return }
                if old == nil && baselineDocument == new { return }
                editGeneration += 1
                scheduleAutosave(new,generation:editGeneration)
            }
    }

    private let themeNames = ["macos-light":"macOS Light", "macos-dark":"macOS Dark", "soft-frost":"Soft Frost", "warm":"Warm", "cinema":"Cinema"]
    private var themePreview: (background: Color, ink: Color, button: Color, accent: Color) {
        let values: [String:[String]] = [
            "macos-light":["#F5F5F7","#1D1D1F","#FFFFFF","#007AFF"],
            "macos-dark":["#1C1C1E","#F5F5F7","#2C2C2E","#0A84FF"],
            "soft-frost":["#263B59","#F6FAFF","#D9E4F0","#007AFF"],
            "warm":["#EDE8DF","#242A2B","#F9F7F1","#475B4D"],
            "cinema":["#111820","#F5F3EE","#202A36","#E6C98A"]]
        let colors = values[theme] ?? values["macos-dark"]!
        return (visualColor(colors[0]),visualColor(colors[1]),visualColor(colors[2]),visualColor(colors[3]))
    }

    private var layoutStep: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                Text("Choose a layout and a visual style.").font(.title3)
                HStack(spacing: 16) {
                    Picker("Style", selection: $theme) {
                        ForEach(["macos-light","macos-dark","soft-frost","warm","cinema"], id: \.self) { Text(themeNames[$0]!).tag($0) }
                    }.frame(width: 240)
                    ForEach([themePreview.background,themePreview.button,themePreview.accent].indices,id: \.self) { i in
                        Circle().fill([themePreview.background,themePreview.button,themePreview.accent][i])
                            .overlay(Circle().stroke(.secondary.opacity(0.3))).frame(width: 24,height: 24)
                    }
                    Text("5 layouts × 5 styles").font(.caption).foregroundStyle(.secondary)
                }
                LazyVGrid(columns: Array(repeating: GridItem(.flexible(),spacing: 16),count: 3),spacing: 16) {
                    layoutChoice("cinema", title: "Cinema", subtitle: "Large title · vertical navigation")
                    layoutChoice("cards", title: "Cards", subtitle: "Two-column buttons · generous spacing")
                    layoutChoice("minimal", title: "Minimal", subtitle: "Wide rows · clear typography")
                    layoutChoice("sidebar", title: "Sidebar", subtitle: "Navigation rail · content on the right")
                    layoutChoice("gallery", title: "Gallery", subtitle: "Three-column cards · collection view")
                }
                Text("The wizard creates Main, film selection, each film’s page, chapter lists and audio/subtitle settings from this project. You can add pages, text and buttons afterwards.")
                    .foregroundStyle(.secondary)
                Label("HDMV export available. BD-J/Xlet export is not implemented.", systemImage: "info.circle").font(.callout)
                Text("Frost uses static translucency rendered into disc graphics. Styles preserve your layout and links. Changing layout creates a new scaffold; Undo can restore it.")
                    .font(.caption).foregroundStyle(.secondary)
            }.padding(.trailing,12).padding(.bottom,12)
        }.scrollIndicators(.visible)
    }

    private func layoutChoice(_ key: String, title: String, subtitle: String) -> some View {
        Button { preset = key } label: {
            VStack(alignment: .leading, spacing: 8) {
                ZStack(alignment: .topLeading) {
                    Rectangle().fill(themePreview.background)
                    VStack(alignment: .leading, spacing: 8) {
                        Text(title).font(.headline).foregroundStyle(themePreview.ink)
                        if key == "cards" || key == "gallery" {
                            let columns = key == "gallery" ? 3 : 2
                            LazyVGrid(columns: Array(repeating: GridItem(.flexible(),spacing: 6),count: columns),spacing: 6) {
                                ForEach(0..<(columns*2),id: \.self) { i in RoundedRectangle(cornerRadius: 4).fill(i == 0 ? themePreview.accent : themePreview.button).frame(height: 22) }
                            }
                        } else if key == "sidebar" {
                            HStack(spacing: 12) {
                                VStack(spacing: 6) { ForEach(0..<3) { i in RoundedRectangle(cornerRadius: 3).fill(i == 0 ? themePreview.accent : themePreview.button).frame(height: 14) } }.frame(width: 70)
                                Rectangle().fill(themePreview.ink.opacity(0.12))
                            }.frame(height: 60)
                        } else {
                            ForEach(0..<3) { i in RoundedRectangle(cornerRadius: 3).fill(i == 0 ? themePreview.accent : themePreview.button).frame(width: key == "minimal" ? 210 : 150,height: 14) }
                        }
                    }.padding(16)
                }.frame(height: 135)
                HStack { Text(title).font(.headline); Spacer(); Image(systemName: preset == key ? "checkmark.circle.fill" : "circle") }
                Text(subtitle).font(.caption).foregroundStyle(.secondary).lineLimit(2)
            }.padding(12).background(preset == key ? Color.accentColor.opacity(0.08) : Color.clear)
                .overlay(Rectangle().stroke(preset == key ? Color.accentColor : Color.secondary.opacity(0.3)))
        }.buttonStyle(.plain)
    }

    @ViewBuilder private var structureStep: some View {
        if let document {
            HStack(alignment: .top, spacing: 24) {
                VStack(alignment: .leading, spacing: 12) {
                    Text("Pages created from your assets").font(.headline)
                    List(document.pages) { page in
                        HStack { Image(systemName: page.id == document.main ? "house" : "rectangle"); Text(page.name); Spacer(); Text("\(page.elements.filter { $0.kind == "button" }.count) buttons").foregroundStyle(.secondary) }
                    }.scrollIndicators(.visible)
                }
                VStack(alignment: .leading, spacing: 16) {
                    Text("Disc playback").font(.headline)
                    Picker("When a film ends", selection: Binding(get: { document.end_mode }, set: { self.document?.end_mode = $0; syncPlaybackLabel() })) {
                        Text("Continue to the next film").tag("chain")
                        Text("Return to Main").tag("single")
                        Text("Repeat the film sequence").tag("repeat")
                    }
                    Text("This policy applies to all films. Play All starts at the first film; choosing another film starts at that point in the sequence. Return to Main mode uses a Play First Film button instead.")
                        .font(.callout).foregroundStyle(.secondary)
                    Text("Film order").font(.headline)
                    List(Array(document.order.enumerated()), id: \.element) { index, id in
                        HStack {
                            Text(studio.summary?.films.first { $0.id == id }?.name ?? id).lineLimit(1)
                            Spacer()
                            Button { moveFilm(index, by: -1) } label: { Image(systemName: "arrow.up") }.disabled(index == 0)
                            Button { moveFilm(index, by: 1) } label: { Image(systemName: "arrow.down") }.disabled(index == document.order.count-1)
                        }
                    }.scrollIndicators(.visible)
                    Text("Audio and subtitles remain scoped to each film. Disc Settings displays the build-time playback policy; runtime policy switching is not implemented.")
                        .font(.caption).foregroundStyle(.secondary)
                }.frame(width: 400)
            }
        }
    }

    @ViewBuilder private var designStep: some View {
        if let document {
            HStack(alignment: .top, spacing: 16) {
                VStack(alignment: .leading, spacing: 12) {
                    Text("PAGES").font(.caption.weight(.semibold)).foregroundStyle(.secondary)
                    List(document.pages, selection: Binding<String?>(get: { pageID }, set: { if let value = $0 { pageID = value; setSelection([]); graphTarget = nil } })) { page in Text(page.name).lineLimit(2).tag(page.id) }.scrollIndicators(.visible)
                    HStack {
                        Button { addPage() } label: { Label("Page", systemImage: "plus") }
                        Button(role: .destructive) { deletePage() } label: { Image(systemName: "trash") }.disabled(pageID == document.main)
                    }
                    if let pi = pageIndex {
                        Text("LAYERS").font(.caption.weight(.semibold)).foregroundStyle(.secondary)
                        List(document.pages[pi].elements, selection: Binding<Set<String>>(get: { selectedIDs }, set: { setSelection($0) })) { item in
                            Label(item.label.isEmpty ? item.id : item.label,systemImage:item.kind == "button" ? "rectangle" : "textformat")
                                .lineLimit(1).tag(item.id)
                        }.frame(height:140).scrollIndicators(.visible).accessibilityLabel("Page elements")
                    }
                    Divider()
                    Text("Drag onto canvas").font(.caption).foregroundStyle(.secondary)
                    Label("Button", systemImage: "rectangle").padding(8).draggable("visual-button")
                    Label("Text", systemImage: "textformat").padding(8).draggable("visual-text")
                }.frame(width: 155)
                if let index = pageIndex {
                    VStack(alignment: .leading, spacing: 12) {
                        HStack {
                            Button("Add Button") { addElement(kind: "button") }
                            Button("Add Text") { addElement(kind: "text") }
                            Toggle("Guides", isOn: $guides).toggleStyle(.checkbox)
                            Spacer()
                            Picker("Style", selection: $theme) {
                                ForEach(["macos-light","macos-dark","soft-frost","warm","cinema"], id: \.self) { Text(themeNames[$0]!).tag($0) }
                            }.labelsHidden().frame(width: 120)
                            Picker("State", selection: $previewState) {
                                Text("Normal").tag("normal"); Text("Selected").tag("selected"); Text("Activated").tag("activated")
                            }.labelsHidden().frame(width: 120)
                        }
                        ScrollView {
                            VisualDesignCanvas(page: document.pages[index], selectedIDs: selectedIDs, state: previewState, guides: guides,
                                select: { ids, primary in
                                    NSApp.keyWindow?.makeFirstResponder(nil)
                                    setSelection(ids, primary: primary)
                                }, updateBoxes: updateElementBoxes,
                                beginDrag: { if let current = self.document { history.beginDrag(current) } },
                                endDrag: { if let current = self.document { history.endDrag(current) } },
                                drop: { kind, x, y in addElement(kind: kind, point: [x,y]) },
                                nudge: { dx, dy in
                                    guard !selectedIDs.isEmpty else { return }
                                    self.document?.pages[index].moveElements(ids: selectedIDs, dx: dx, dy: dy)
                                },
                                deleteSelection: deleteSelectedElements,
                                duplicateSelection: duplicateSelectedElements)
                            Text("Draft layout · drag/resize on 8 px grid · Shift-click or drag empty space to multi-select · Arrow keys nudge.")
                                .font(.caption).foregroundStyle(.secondary)
                            if let elementIndex {
                                Text("\(document.pages[index].elements[elementIndex].id) → \(document.pages[index].elements[elementIndex].action)")
                                    .font(.caption.monospaced()).textSelection(.enabled)
                            }
                        }.scrollIndicators(.visible)
                    }.frame(maxWidth: .infinity)
                    ScrollView {
                        VStack(alignment: .leading, spacing: 16) {
                            if selectedIDs.count > 1 { multiSelectionProperties(page: index) }
                            else if let elementIndex { elementProperties(page: index, element: elementIndex) }
                            else { Text("Click an element, drag to marquee-select, or choose in Layers.").font(.callout).foregroundStyle(.secondary) }
                            pageProperties(index)
                        }.padding(.trailing, 8)
                    }.scrollIndicators(.visible).frame(width: 260)
                }
            }
        }
    }

    @ViewBuilder private var connectionStep: some View {
        if let document {
            let graph = VisualMenuGraph(document:document,targets:targets,includeUnusedAssets:showUnusedAssets)
            HStack(alignment:.top,spacing:16) {
                VStack(alignment:.leading,spacing:10) {
                    HStack {
                        Button("Add Page") { addPage() }.disabled(graphTarget != nil)
                        Button("Disc Playback…") { step = 1 }
                        Button("Auto Arrange") { self.document?.node_positions = nil }.disabled(document.node_positions == nil)
                        Menu("Jump to…") {
                            Section("Pages") {
                                ForEach(document.pages) { page in
                                    Button(page.name) { pageID = page.id; setSelection([]); graphTarget = nil }
                                }
                            }
                            let assetNodes = graph.nodes.filter { $0.kind != "page" }
                            if !assetNodes.isEmpty {
                                Section("Films & Assets") {
                                    ForEach(assetNodes) { node in
                                        Button(node.title) { graphTarget = node.id; setSelection([]) }
                                    }
                                }
                            }
                        }.frame(width: 110)
                        Spacer()
                        Button("Fit") {
                            graphZoom = min(1.0, max(0.2, min(740.0 / graph.size.width, 460.0 / graph.size.height)))
                        }
                        Text("\(Int(graphZoom*100))%").font(.caption.monospacedDigit()).frame(width:38)
                        Slider(value:$graphZoom,in:0.15...1.5).frame(width:100).accessibilityLabel("Graph zoom")
                    }
                    Toggle("Show unused chapters & tracks",isOn:$showUnusedAssets).toggleStyle(.checkbox).font(.caption)
                    VisualMenuGraphView(graph:graph,zoom:graphZoom,selectedNode:graphTarget ?? "menu:"+pageID,selectedPort:elementID,
                        select: { node,port in
                            NSApp.keyWindow?.makeFirstResponder(nil)
                            if node.hasPrefix("menu:") { pageID=String(node.dropFirst(5));setSelection(port.map { [$0] } ?? [], primary: port);graphTarget=nil }
                            else { graphTarget=node;setSelection([]) }
                            error=nil
                        },openPage: { page in pageID=page;setSelection([]);graphTarget=nil;workspace="layout" },
                        connect: { source,port,target in connect(page:String(source.dropFirst(5)),element:port,to:target) },
                        move: { node,x,y in
                            if self.document?.node_positions == nil { self.document?.node_positions = [:] }
                            self.document?.node_positions?[node] = [x,y]
                        },beginMove: { if let current=self.document { history.beginDrag(current) } },
                        endMove: { if let current=self.document { history.endDrag(current) } })
                    HStack(spacing:16) {
                        Label("Activate",systemImage:"arrow.right").foregroundStyle(Color.accentColor)
                        Label("Film ends",systemImage:"arrow.turn.down.right").foregroundStyle(.green)
                        Label("Belongs to",systemImage:"line.diagonal").foregroundStyle(.secondary)
                        Spacer();Text("\(graph.nodes.count) nodes").foregroundStyle(.secondary)
                    }.font(.caption)
                    Text("Drag a button’s output dot to a destination node. Drag headers to arrange; double-click a page to design it. Green/dotted relationships are derived from playback and film assets.")
                        .font(.caption).foregroundStyle(.secondary)
                }.frame(maxWidth:.infinity,maxHeight:.infinity)
                ScrollView {
                    VStack(alignment:.leading,spacing:16) {
                        if let target=graphTarget,let node=graph.nodes.first(where: { $0.id == target }) {
                            Text(node.kind.capitalized).font(.headline)
                            Text(node.title).textSelection(.enabled)
                            Text(node.id).font(.caption.monospaced()).textSelection(.enabled).foregroundStyle(.secondary)
                            Text(node.kind == "title" ? "Film end connections follow Disc Playback and film order. Chapters and tracks belong to this film." : "This is an input asset. Connect a page button to it; edit chapters and tracks in the Project workspace.").font(.callout).foregroundStyle(.secondary)
                            if node.kind == "title" { Button("Disc Playback…") { step=1 } }
                        } else if let pi=pageIndex {
                            Button("Design Page Layout") { workspace="layout" }
                            if let ei=elementIndex {
                                Picker("State",selection:$previewState) {
                                    Text("Normal").tag("normal");Text("Selected").tag("selected");Text("Activated").tag("activated")
                                }
                                elementProperties(page:pi,element:ei)
                            } else {
                                Text("Select a button row to edit its label, style or destination.").font(.callout).foregroundStyle(.secondary)
                            }
                            pageProperties(pi)
                            Button("Delete Page",role:.destructive) { deletePage() }.disabled(pageID == document.main)
                        }
                    }.padding(.trailing,8)
                }.frame(width:260).scrollIndicators(.visible)
            }
        }
    }

    private func connect(page:String,element:String,to target:String) {
        guard var next=document else { return }
        do {
            try next.connect(page:page,element:element,to:target,targets:targets)
            document=next;pageID=page;elementID=element;graphTarget=nil;error=nil
        } catch { self.error=error.localizedDescription }
    }

    private func pageBinding<T>(_ index: Int, _ key: WritableKeyPath<VisualMenuPage,T>) -> Binding<T> {
        Binding(get: { document!.pages[index][keyPath: key] }, set: { document?.pages[index][keyPath: key] = $0 })
    }
    private func elementBinding<T>(_ page: Int, _ index: Int, _ key: WritableKeyPath<VisualMenuElement,T>) -> Binding<T> {
        Binding(get: { document!.pages[page].elements[index][keyPath: key] }, set: { document?.pages[page].elements[index][keyPath: key] = $0 })
    }

    private func pageProperties(_ index: Int) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("PAGE").font(.caption.weight(.semibold)).foregroundStyle(.secondary)
            Text("Page name").font(.caption).foregroundStyle(.secondary)
            TextField("Page name", text: Binding(get: { document!.pages[index].name },set: { value in
                let id = document!.pages[index].id
                document?.renamePage(id,to:value)
            })).textFieldStyle(.roundedBorder).accessibilityIdentifier("visual-page-name")
            Text("Stable ID: " + document!.pages[index].id).font(.caption2.monospaced()).foregroundStyle(.secondary)
            if let heading = document!.pages[index].elements.firstIndex(where: { $0.id == "heading" && $0.kind == "text" }) {
                Text("Heading on screen").font(.caption).foregroundStyle(.secondary)
                TextField("Heading on screen",text:elementBinding(index,heading,\.label)).textFieldStyle(.roundedBorder)
                    .accessibilityIdentifier("visual-page-heading")
            }
            Picker("Film context", selection: Binding(get: { document!.pages[index].film_id ?? "" }, set: { document?.pages[index].film_id = $0.isEmpty ? nil : $0 })) {
                Text("Disc / navigation page").tag("")
                ForEach(studio.summary?.films ?? []) { Text($0.name).tag($0.id) }
            }
            VisualColorField(title: "Background", hex: pageBinding(index, \.color))
            Toggle("Gradient", isOn: pageBinding(index, \.gradient))
            if document!.pages[index].gradient { VisualColorField(title: "Second color", hex: pageBinding(index, \.secondary)) }
            HStack {
                Button("Background Image…") {
                    if let url = studio.choose(extensions: ["png","jpg","jpeg","webp"]).first { document?.pages[index].image = url.path }
                }
                Button("Clear") { document?.pages[index].image = "" }
            }
            Text(document!.pages[index].image.isEmpty ? "No image" : URL(fileURLWithPath: document!.pages[index].image).lastPathComponent)
                .font(.caption).foregroundStyle(.secondary).lineLimit(1)
            Stepper("Image opacity: \(document!.pages[index].image_opacity)%", value: pageBinding(index, \.image_opacity), in: 0...100)
        }
    }

    private func elementProperties(page: Int, element: Int) -> some View {
        let item = document!.pages[page].elements[element]
        let binding = Binding(get: { document!.pages[page].elements[element] }, set: { document?.pages[page].elements[element] = $0 })
        return VStack(alignment: .leading, spacing: 12) {
            Text(item.kind == "button" ? "BUTTON" : "TEXT").font(.caption.weight(.semibold)).foregroundStyle(.secondary)
            TextEditor(text: elementBinding(page, element, \.label)).font(.body).frame(height: 72).border(.secondary.opacity(0.3))
            Picker("Font", selection: Binding(get: { item.font_family ?? "Noto Sans" },set: { document?.pages[page].elements[element].font_family = $0 })) {
                Text("Noto Sans").tag("Noto Sans");Text("Liberation Sans").tag("Liberation Sans")
            }
            Stepper("Font size: \(item.font_size)", value: elementBinding(page, element, \.font_size), in: 16...100)
            HStack {
                Toggle("Bold",isOn:Binding(get: { item.font_weight == 700 },set: { document?.pages[page].elements[element].font_weight = $0 ? 700 : 400 }))
                Toggle("Italic",isOn:Binding(get: { item.italic ?? false },set: { document?.pages[page].elements[element].italic = $0 }))
            }.toggleStyle(.checkbox)
            VisualElementStateFields(element: binding, state: item.kind == "button" ? previewState : "normal")
            if item.role == "sequence" {
                Text("This action follows disc playback/order. You can edit its label; review custom labels when changing playback mode.")
                    .font(.caption).foregroundStyle(.secondary)
            }
            if item.kind == "button" {
                Picker("On activate", selection: Binding(get: { item.action },set: { connect(page:document!.pages[page].id,element:item.id,to:$0) })) {
                    Section("Pages") {
                        ForEach(document!.pages) { target in Text("Page · \(target.name)").tag("menu:" + target.id) }
                    }
                    Section("Films, chapters & streams") {
                        ForEach(targets.filter { target in
                            let parts = target.id.split(separator: ":")
                            return !["audio","subtitle"].contains(String(parts[0])) || String(parts[1]) == document!.pages[page].film_id
                        }) { Text($0.label).tag($0.id) }
                    }
                }.disabled(item.role == "sequence")
                if item.action.hasPrefix("menu:") {
                    Button("Design Destination Page") {
                        pageID = String(item.action.dropFirst(5)); setSelection([]); graphTarget = nil
                    }.disabled(item.action == "menu:"+pageID)
                }
                Button("Create Linked Page…") { addPage(fromSelection: true) }
                    .disabled(item.role == "sequence")
            }
            HStack {
                ForEach(0..<2) { index in
                    VStack(alignment: .leading) {
                        Text(["X","Y"][index]).font(.caption)
                        TextField("", value: Binding(get: { item.box[index] }, set: { value in
                            document?.pages[page].elements[element].box[index] = value
                        }), format: .number.grouping(.never)).textFieldStyle(.roundedBorder)
                    }
                }
            }
            HStack {
                ForEach(2..<4) { index in
                    VStack(alignment: .leading) {
                        Text(["Width","Height"][index-2]).font(.caption)
                        TextField("", value: Binding(get: { item.box[index] }, set: { value in
                            document?.pages[page].elements[element].box[index] = value
                        }), format: .number.grouping(.never)).textFieldStyle(.roundedBorder)
                    }
                }
            }
            if item.kind == "button" { Stepper("Corner radius: \(item.radius)", value: elementBinding(page, element, \.radius), in: 0...32) }
            HStack {
                Button("Duplicate") { duplicateSelectedElements() }
                Button("Delete Element", role: .destructive) { deleteSelectedElements() }
            }
        }
    }

    private func multiSelectionProperties(page: Int) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("SELECTION (\(selectedIDs.count))").font(.caption.weight(.semibold)).foregroundStyle(.secondary)
            Text("Align").font(.caption).foregroundStyle(.secondary)
            HStack(spacing: 6) {
                Button { document?.pages[page].alignElements(ids: selectedIDs, alignment: .left) } label: { Image(systemName: "align.horizontal.left") }.help("Align Left")
                Button { document?.pages[page].alignElements(ids: selectedIDs, alignment: .centerX) } label: { Image(systemName: "align.horizontal.center") }.help("Align Center")
                Button { document?.pages[page].alignElements(ids: selectedIDs, alignment: .right) } label: { Image(systemName: "align.horizontal.right") }.help("Align Right")
                Button { document?.pages[page].alignElements(ids: selectedIDs, alignment: .top) } label: { Image(systemName: "align.vertical.top") }.help("Align Top")
                Button { document?.pages[page].alignElements(ids: selectedIDs, alignment: .centerY) } label: { Image(systemName: "align.vertical.center") }.help("Align Middle")
                Button { document?.pages[page].alignElements(ids: selectedIDs, alignment: .bottom) } label: { Image(systemName: "align.vertical.bottom") }.help("Align Bottom")
            }
            if selectedIDs.count >= 3 {
                Text("Distribute").font(.caption).foregroundStyle(.secondary)
                HStack(spacing: 8) {
                    Button("Horizontal") { document?.pages[page].distributeElements(ids: selectedIDs, axis: .horizontal) }
                    Button("Vertical") { document?.pages[page].distributeElements(ids: selectedIDs, axis: .vertical) }
                }
            }
            HStack {
                Button("Duplicate") { duplicateSelectedElements() }
                Button("Delete Selected", role: .destructive) { deleteSelectedElements() }
            }
        }
    }

    private func setSelection(_ ids: Set<String>, primary: String? = nil) {
        selectedIDs = ids
        if let primary, ids.contains(primary) { elementID = primary }
        else if ids.count == 1 { elementID = ids.first }
        else { elementID = nil }
    }

    private func updateElementBoxes(_ updates: [String: [Int]]) {
        guard let pi = pageIndex else { return }
        for (id, box) in updates {
            if let ei = document?.pages[pi].elements.firstIndex(where: { $0.id == id }) {
                document?.pages[pi].elements[ei].box = box
            }
        }
    }

    private func duplicateSelectedElements() {
        guard let pi = pageIndex, !selectedIDs.isEmpty else { return }
        if let created = document?.pages[pi].duplicateElements(ids: selectedIDs), !created.isEmpty {
            setSelection(Set(created), primary: created.first)
        }
    }

    private func deleteSelectedElements() {
        guard let pi = pageIndex, !selectedIDs.isEmpty else { return }
        document?.pages[pi].elements.removeAll { selectedIDs.contains($0.id) }
        setSelection([])
    }

    private func freeBox(on page: VisualMenuPage) -> [Int]? {
        var candidates: [[Int]] = []
        switch document?.preset {
        case "sidebar": candidates = (0..<6).map { [120,140+$0*130,560,104] }
        case "gallery": candidates = (0..<9).map { [120+($0%3)*580,360+($0/3)*210,520,180] }
        case "cards": candidates = (0..<8).map { [120+($0%2)*840,360+($0/2)*150,800,120] }
        default: candidates = (0..<6).map { [120,340+$0*100,document?.preset == "minimal" ? 900 : 720,84] }
        }
        for box in candidates {
            let x=box[0],y=box[1],w=box[2],h=box[3]
            guard x+w <= 1824, y+h <= 1026 else { continue }
            if !page.elements.filter({ $0.kind == "button" || !$0.label.isEmpty }).contains(where: { item in
                let b=item.box; return x < b[0]+b[2] && b[0] < x+w && y < b[1]+b[3] && b[1] < y+h
            }) { return box }
        }
        return nil
    }

    private func newElement(kind: String, action: String, box: [Int]) -> VisualMenuElement? {
        guard var item = document?.pages.flatMap(\.elements).first(where: { $0.kind == "button" }) else { return nil }
        item.id = "element-" + UUID().uuidString.prefix(8).lowercased()
        item.kind = kind; item.role = nil; item.label = kind == "button" ? "New Button" : "New Text"
        item.action = kind == "button" ? action : ""; item.box = box
        item.font_size = kind == "button" ? 32 : 48; item.radius = kind == "button" ? 8 : 0
        return item
    }

    private func addElement(kind: String, point: [Int]? = nil) {
        guard let pi = pageIndex, let page = document?.pages[pi] else { return }
        let box: [Int]
        if let point { box = [min(1504,max(96,point[0])),min(946,max(54,point[1])),320,80] }
        else if let free = freeBox(on: page) { box = free }
        else { error = "No free preset slot. Move or resize existing buttons, then drag a new element onto the canvas."; return }
        guard let element = newElement(kind: kind, action: "menu:"+(document?.main ?? "main"), box: box) else { return }
        document?.pages[pi].elements.append(element); setSelection([element.id], primary: element.id); error = nil
    }

    private func addPage(fromSelection: Bool = false) {
        guard let pi = pageIndex, var page = document?.pages.first else { return }
        let selected = fromSelection ? elementIndex : nil
        guard selected != nil || freeBox(on: document!.pages[pi]) != nil else {
            error = "Make space for a link button on this page before adding a new page."; return
        }
        let name = selected.map { document!.pages[pi].elements[$0].label } ?? "New Page"
        let id = "page-" + UUID().uuidString.prefix(8).lowercased()
        let parent = pageID
        page.id = id; page.name = String(name.prefix(160)); page.film_id = document?.pages[pi].film_id
        page.elements = page.elements.filter { $0.kind == "text" }
        if !page.elements.isEmpty { page.elements[0].label = page.name }
        if page.elements.count > 1 { page.elements[1].label = "" }
        guard var back = newElement(kind: "button", action: "menu:"+parent, box: [120,930,300,72]) else { return }
        back.label = "Back"; page.elements.append(back)
        if let selected {
            document?.pages[pi].elements[selected].action = "menu:"+id
        } else {
            guard var link = newElement(kind: "button", action: "menu:"+id, box: freeBox(on: document!.pages[pi])!) else { return }
            link.label = "New Page"; document?.pages[pi].elements.append(link)
        }
        document?.pages.append(page); pageID = id; setSelection([]); graphTarget = nil; error = nil
    }

    private func deletePage() {
        guard let document, pageID != document.main else { return }
        if document.pages.flatMap(\.elements).contains(where: { $0.action == "menu:"+pageID }) {
            error = "Change or remove the buttons linking to this page before deleting it."; return
        }
        self.document?.pages.removeAll { $0.id == pageID }; self.document?.node_positions?.removeValue(forKey:"menu:"+pageID); pageID = document.main; setSelection([]); graphTarget = nil
    }

    private func moveFilm(_ index: Int, by delta: Int) {
        guard let document, document.order.indices.contains(index+delta) else { return }
        self.document?.order.swapAt(index,index+delta); syncPlaybackLabel()
    }

    private func syncPlaybackLabel() {
        guard let document, let first = document.order.first else { return }
        for pi in document.pages.indices {
            for ei in document.pages[pi].elements.indices where document.pages[pi].elements[ei].role == "sequence" {
                let label = document.pages[pi].elements[ei].label
                if ["Play All","Play First Film","Repeat All"].contains(label) || label.isEmpty {
                    self.document?.pages[pi].elements[ei].label = ["chain":"Play All","single":"Play First Film","repeat":"Repeat All"][document.end_mode] ?? "Play First Film"
                }
                self.document?.pages[pi].elements[ei].action = "title:"+first
            }
        }
    }

    private func restore(redo: Bool) {
        guard !pending, let current = document, let previous = history.restore(current: current, redo: redo) else { return }
        document = previous
        preset = previous.preset; theme = previous.theme ?? "cinema"
        let validIDs = Set(previous.pages.first(where: { $0.id == pageID })?.elements.map(\.id) ?? [])
        let kept = selectedIDs.intersection(validIDs)
        setSelection(kept, primary: elementID.flatMap { kept.contains($0) ? $0 : nil })
        graphTarget = nil; error = nil
    }

    private func load(nextStep: Int? = nil) async {
        if let document, document.preset == preset && (document.theme ?? "cinema") == theme { step = nextStep ?? 1; return }
        let openingSource = source != nil && document == nil
        pending = true; error = nil
        defer { pending = false }
        do {
            let engine = Engine(.init(root: URL(fileURLWithPath: studio.root), python: URL(fileURLWithPath: studio.python)))
            let command: EngineCommand
            if openingSource { command = .loadVisualMenu(project,source!) }
            else if let document, document.preset == preset {
                command = .restyleVisualMenu(project,theme,String(decoding: try JSONEncoder().encode(document),as: UTF8.self))
            } else { command = .seedVisualMenu(project,preset,theme) }
            let result = try await engine.run(command)
            let session = try JSONDecoder().decode(VisualMenuSession.self, from: Data(result.output.utf8))
            let sameLayout = document?.preset == session.document.preset
            if openingSource { baselineDocument = session.document }
            var updated = session.document
            let added = try updated.includeNewFilms(from: session.targets)
            document = updated; targets = session.targets
            addedFilmIDs = added
            if !added.isEmpty { showUnusedAssets = true }
            if !sameLayout || !session.document.pages.contains(where: { $0.id == pageID }) {
                pageID = session.document.main; setSelection([])
            }
            preset = session.document.preset; theme = session.document.theme ?? "cinema"
            step = nextStep ?? (openingSource && added.isEmpty ? 2 : 1)
        } catch { self.error = error.localizedDescription }
    }

    private var sourceOpeningPanel: some View {
        VStack(alignment:.leading,spacing:16) {
            Text(pending ? "Opening saved design…" : "Saved design could not be opened").font(.title3)
            Text(source?.path ?? "").font(.callout).textSelection(.enabled)
            if pending { ProgressView() }
            else { Button("Retry") { Task { await load();await checkRecovery() } } }
            Text("This window will not replace a failed source load with a new template.").font(.caption).foregroundStyle(.secondary)
            Spacer()
        }.frame(maxWidth:.infinity,alignment:.leading)
    }

    private var recoveryOpeningPanel: some View {
        VStack(alignment:.leading,spacing:16) {
            Text("Design recovery could not be checked").font(.title3)
            Text("Keep the recovery folder intact. Editing is paused until saved drafts can be checked.")
            if let store=recoveryStore {
                Text(store.location(project:project,source:source).path).font(.caption).textSelection(.enabled)
                Button("Reveal Draft Folder") { studio.reveal(store.location(project:project,source:source)) }
            }
            Button("Retry Recovery") { Task { error=nil;await checkRecovery() } }
            Spacer()
        }.frame(maxWidth:.infinity,alignment:.leading)
    }

    @ViewBuilder private var recoveryPanel: some View {
        if let draft=recoveryCandidate {
            VStack(alignment:.leading,spacing:20) {
                Label("A newer design draft is available",systemImage:"doc.badge.clock").font(.title2)
                Text("Saved on "+draft.updated.formatted(date:.abbreviated,time:.standard))
                Text(draft.source ?? "New design — source not exported yet").font(.callout).textSelection(.enabled)
                Text("\(draft.document.pages.count) pages · \(draft.document.pages.filter { !$0.image.isEmpty }.count) backgrounds. Resume to keep text, buttons, deleted pages and connections.").foregroundStyle(.secondary)
                HStack {
                    Button("Resume Draft") { Task { await resume(draft) } }.buttonStyle(.borderedProminent)
                    if document != nil || source == nil {
                        Button("Discard Draft & Use Saved Source",role:.destructive) {
                            Task {
                                do {
                                    try await recoveryStore?.dismissRecovery(project:URL(fileURLWithPath:draft.project),source:draft.source.map { URL(fileURLWithPath:$0) })
                                    recoveryCandidate=nil
                                    studio.visualSourceNeedsExport=needsExport
                                } catch { self.error=error.localizedDescription }
                            }
                        }
                    }
                }
                Spacer()
            }.frame(maxWidth:.infinity,alignment:.leading)
        }
    }

    private func checkRecovery() async {
        guard let store=recoveryStore else { recoveryChecked=true;return }
        do {
            let draft:VisualDraft?
            if let initialRecovery { draft=initialRecovery }
            else { draft=try await store.latest(project:project,source:source) }
            if let candidate=draft,candidate.needsExport {
                autosaveTask?.cancel();recoveryCandidate=candidate
                studio.visualSourceNeedsExport=true;studio.visualDraftOrigin=source
            }
            recoveryChecked=true
            if recoveryCandidate == nil,let document,needsExport {
                editGeneration += 1;scheduleAutosave(document,generation:editGeneration)
            }
        } catch { self.error=error.localizedDescription }
    }
    private func resume(_ draft:VisualDraft) async {
        error=nil
        storedDocumentChange=draft.document
        document=draft.document;preset=draft.document.preset;theme=draft.document.theme ?? "cinema"
        pageID=draft.document.main;elementID=nil;step=2;workspace="layout"
        editGeneration += 1;savedGeneration=editGeneration;savedAt=draft.updated;lastSavedDraft=draft
        recoveryCandidate=nil;studio.visualSourceNeedsExport=true;studio.visualDraftOrigin=source
        if draft.project != project.standardizedFileURL.path || draft.source != source?.standardizedFileURL.path {
            savedGeneration=editGeneration-1;scheduleAutosave(draft.document,generation:editGeneration)
        }
        if initialSession == nil {
            do {
                let engine=Engine(.init(root:URL(fileURLWithPath:studio.root),python:URL(fileURLWithPath:studio.python)))
                let result=try await engine.run(.visualTargets(project))
                targets=try JSONDecoder().decode([VisualMenuSession.Target].self,from:Data(result.output.utf8))
                var updated=draft.document
                let added=try updated.includeNewFilms(from:targets)
                if !added.isEmpty {
                    addedFilmIDs=added;showUnusedAssets=true
                    document=updated;step=1
                }
            } catch { self.error="Draft restored. Project targets could not be refreshed: "+error.localizedDescription }
        }
    }
    private func scheduleAutosave(_ snapshot:VisualMenuDocument,generation:Int) {
        autosaveTask?.cancel()
        guard let store=recoveryStore else { return }
        let requiresExport=snapshot != baselineDocument
        autosaveTask=Task {
            do {
                try await Task.sleep(nanoseconds:350_000_000)
                let saved=try await store.save(document:snapshot,project:project,source:source,needsExport:requiresExport)
                guard !Task.isCancelled,generation == editGeneration else { return }
                savedGeneration=generation;savedAt=saved.updated;lastSavedDraft=saved
            } catch is CancellationError {} catch {
                if generation == editGeneration { self.error="Design draft could not be saved: "+error.localizedDescription }
            }
        }
    }
    private func flushDraft() async -> Bool {
        if pending && document != nil { error="Wait for the current design operation before closing.";return false }
        if recoveryCandidate != nil { return true }
        if recoveryStore != nil && !recoveryChecked && document != nil { return false }
        // Commit the active numeric/text field before taking the snapshot.
        NSApp.keyWindow?.makeFirstResponder(nil)
        await Task.yield()
        guard let store=recoveryStore,let snapshot=document else { return true }
        if draftProtected { return true }
        autosaveTask?.cancel();draftSaving=true
        defer { draftSaving=false }
        let generation=editGeneration
        do {
            let saved=try await store.save(document:snapshot,project:project,source:source,needsExport:snapshot != baselineDocument)
            if generation == editGeneration { savedGeneration=generation;savedAt=saved.updated;lastSavedDraft=saved }
            return generation == editGeneration
        } catch { self.error="Design draft was not saved. Keep this window open: "+error.localizedDescription;return false }
    }
    private func save() async {
        guard studio.project == project,!studio.busy,await flushDraft(),
              let destination=studio.saveURL("VisualMenu-"+UUID().uuidString.prefix(6)) else { return }
        NSApp.keyWindow?.makeFirstResponder(nil);await Task.yield()
        guard let current=document else { return }
        let exportDocument=(savedGeneration == editGeneration ? lastSavedDraft?.document : nil) ?? current
        pending=true;error=nil
        defer { pending=false }
        do {
            let json=String(decoding:try JSONEncoder().encode(exportDocument),as:UTF8.self)
            let engine=Engine(.init(root:URL(fileURLWithPath:studio.root),python:URL(fileURLWithPath:studio.python)))
            _ = try await engine.run(.saveVisualMenu(project,destination,json))
            if source == nil { try await recoveryStore?.dismissRecovery(project:project,source:nil) }
            studio.loadSource(destination);dismiss()
        } catch { self.error=error.localizedDescription }
    }

}

private struct VisualElementStateFields: View {
    @Binding var element: VisualMenuElement
    let state: String
    private var binding: Binding<VisualMenuState> {
        Binding(get: {
            switch state { case "selected": return element.selected; case "activated": return element.activated; default: return element.normal }
        }, set: { value in
            switch state { case "selected": element.selected = value; case "activated": element.activated = value; default: element.normal = value }
        })
    }
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(state.capitalized + " State").font(.headline)
            VisualColorField(title: "Text", hex: binding.text)
            if element.kind == "button" {
                VisualColorField(title: "Fill", hex: binding.fill)
                VisualColorField(title: "Border", hex: binding.border)
                Stepper("Fill opacity: \(binding.wrappedValue.opacity)%", value: binding.opacity, in: 0...100)
            }
        }
    }
}

#endif
