// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI
import AppKit
import StudioCore

private func visualColor(_ hex: String) -> Color {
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
    @Environment(\.dismiss) private var dismiss
    @State private var step = 0
    @State private var preset = "cinema"
    @State private var theme = "macos-dark"
    @State private var document: VisualMenuDocument?
    @State private var targets: [VisualMenuSession.Target] = []
    @State private var pageID = "main"
    @State private var elementID: String?
    @State private var previewState = "normal"
    @State private var guides = true
    @State private var pending = false
    @State private var error: String?
    @State private var history = VisualMenuHistory()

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
                    Text(["1 · Choose a layout", "2 · Review pages & playback", "3 · Design & connect"][step]).foregroundStyle(.secondary)
                }
                Spacer()
                if step > 0 {
                    Button("Undo") { restore(redo: false) }.disabled(!history.canUndo || pending)
                    Button("Redo") { restore(redo: true) }.disabled(!history.canRedo || pending)
                }
                Text("HDMV · 1920 × 1080").font(.caption).foregroundStyle(.secondary)
            }
            Divider()
            Group {
                if step == 0 { layoutStep }
                else if step == 1 { structureStep }
                else { designStep }
            }.frame(maxWidth: .infinity, maxHeight: .infinity).disabled(pending)
            if let error { Text(error).font(.callout).foregroundStyle(.red).textSelection(.enabled).lineLimit(4) }
            Divider()
            HStack {
                Button("Cancel") { dismiss() }.keyboardShortcut(.cancelAction).disabled(pending)
                if step > 0 { Button("Back") { step -= 1 }.disabled(pending) }
                Spacer()
                if pending { ProgressView().controlSize(.small) }
                if step < 2 {
                    Button("Next") {
                        if step == 0 { Task { await load() } } else { step = 2 }
                    }.buttonStyle(.borderedProminent).disabled(pending)
                } else {
                    Text("Creates a new source folder; existing sources stay intact.").font(.caption).foregroundStyle(.secondary)
                    Button("Create Source…") { Task { await save() } }.buttonStyle(.borderedProminent)
                        .disabled(pending || studio.busy || studio.project != project)
                }
            }
        }.padding(24).frame(width: 1140, height: 720)
            .task {
                if let initialSession {
                    document = initialSession.document; targets = initialSession.targets
                    preset = initialSession.document.preset; theme = initialSession.document.theme ?? "cinema"
                    pageID = initialSession.document.main
                    elementID = initialSession.document.pages.first(where: { $0.id == pageID })?.elements.first(where: { $0.kind == "button" })?.id
                    step = 2
                } else if source != nil { await load() }
            }
            .onAppear { studio.visualDesignerUndo = { redo in restore(redo: redo) } }
            .onDisappear { studio.visualDesignerUndo = nil }
            .onChange(of: pageID) { _, _ in elementID = nil }
            .onChange(of: theme) { _, value in
                if step == 2, !pending, let document, (document.theme ?? "cinema") != value {
                    Task { await load(nextStep: 2) }
                }
            }
            .onChange(of: document) { old, new in
                history.record(from: old, to: new)
                if let new, !new.pages.contains(where: { $0.id == pageID }) { pageID = new.main }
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
                    List(document.pages, selection: Binding<String?>(get: { pageID }, set: { if let value = $0 { pageID = value } })) { page in Text(page.name).lineLimit(2).tag(page.id) }.scrollIndicators(.visible)
                    HStack {
                        Button { addPage() } label: { Label("Page", systemImage: "plus") }
                        Button(role: .destructive) { deletePage() } label: { Image(systemName: "trash") }.disabled(pageID == document.main)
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
                            VisualDesignCanvas(page: document.pages[index], selected: elementID, state: previewState, guides: guides,
                                select: { id in
                                    NSApp.keyWindow?.makeFirstResponder(nil)
                                    elementID = id
                                }, move: moveElement,
                                beginDrag: { if let current = self.document { history.beginDrag(current) } },
                                endDrag: { if let current = self.document { history.endDrag(current) } },
                                drop: { kind, x, y in addElement(kind: kind, point: [x,y]) })
                            Text("Draft layout · drag on an 8 px grid · Build + Test checks the rendered HTML and HDMV result.")
                                .font(.caption).foregroundStyle(.secondary)
                            if let elementIndex {
                                Text("\(document.pages[index].elements[elementIndex].id) → \(document.pages[index].elements[elementIndex].action)")
                                    .font(.caption.monospaced()).textSelection(.enabled)
                            }
                        }.scrollIndicators(.visible)
                    }.frame(maxWidth: .infinity)
                    ScrollView {
                        VStack(alignment: .leading, spacing: 16) {
                            pageProperties(index)
                            if let elementIndex { elementProperties(page: index, element: elementIndex) }
                        }.padding(.trailing, 8)
                    }.scrollIndicators(.visible).frame(width: 260)
                }
            }
        }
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
            TextField("Page name", text: pageBinding(index, \.name)).textFieldStyle(.roundedBorder)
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
            Divider()
            Text(item.kind == "button" ? "BUTTON" : "TEXT").font(.caption.weight(.semibold)).foregroundStyle(.secondary)
            TextEditor(text: elementBinding(page, element, \.label)).font(.body).frame(height: 72).border(.secondary.opacity(0.3))
            if item.role == "sequence" {
                Text("This action follows disc playback/order. You can edit its label; review custom labels when changing playback mode.")
                    .font(.caption).foregroundStyle(.secondary)
            }
            if item.kind == "button" {
                Picker("On activate", selection: elementBinding(page, element, \.action)) {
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
                        pageID = String(item.action.dropFirst(5))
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
            Stepper("Font size: \(item.font_size)", value: elementBinding(page, element, \.font_size), in: 16...100)
            if item.kind == "button" { Stepper("Corner radius: \(item.radius)", value: elementBinding(page, element, \.radius), in: 0...32) }
            VisualElementStateFields(element: binding, state: item.kind == "button" ? previewState : "normal")
            Button("Delete Element", role: .destructive) {
                document?.pages[page].elements.remove(at: element); elementID = nil
            }
        }
    }

    private func moveElement(_ id: String, _ x: Int, _ y: Int) {
        guard let pi = pageIndex, let ei = document?.pages[pi].elements.firstIndex(where: { $0.id == id }) else { return }
        document?.pages[pi].elements[ei].box[0] = x
        document?.pages[pi].elements[ei].box[1] = y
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
        document?.pages[pi].elements.append(element); elementID = element.id; error = nil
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
        document?.pages.append(page); pageID = id; error = nil
    }

    private func deletePage() {
        guard let document, pageID != document.main else { return }
        if document.pages.flatMap(\.elements).contains(where: { $0.action == "menu:"+pageID }) {
            error = "Change or remove the buttons linking to this page before deleting it."; return
        }
        self.document?.pages.removeAll { $0.id == pageID }; pageID = document.main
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
        elementID = nil; error = nil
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
            document = session.document; targets = session.targets
            if !sameLayout || !session.document.pages.contains(where: { $0.id == pageID }) {
                pageID = session.document.main; elementID = nil
            }
            preset = session.document.preset; theme = session.document.theme ?? "cinema"
            step = nextStep ?? (openingSource ? 2 : 1)
        } catch { self.error = error.localizedDescription }
    }

    private func save() async {
        guard let document, studio.project == project, !studio.busy,
              let destination = studio.saveURL("VisualMenu-"+UUID().uuidString.prefix(6)) else { return }
        pending = true; error = nil
        defer { pending = false }
        do {
            let json = String(decoding: try JSONEncoder().encode(document), as: UTF8.self)
            let engine = Engine(.init(root: URL(fileURLWithPath: studio.root), python: URL(fileURLWithPath: studio.python)))
            _ = try await engine.run(.saveVisualMenu(project,destination,json))
            studio.loadSource(destination); dismiss()
        } catch { self.error = error.localizedDescription }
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

private struct VisualDesignCanvas: View {
    let page: VisualMenuPage
    let selected: String?
    let state: String
    let guides: Bool
    let select: (String) -> Void
    let move: (String, Int, Int) -> Void
    let beginDrag: () -> Void
    let endDrag: () -> Void
    let drop: (String, Int, Int) -> Void
    @State private var dragStart: [Int]?
    @State private var backgroundImage: NSImage?

    var body: some View {
        GeometryReader { proxy in
            let scale = proxy.size.width/1920
            ZStack(alignment: .topLeading) {
                Rectangle().fill(page.gradient ? AnyShapeStyle(LinearGradient(colors: [visualColor(page.color),visualColor(page.secondary)], startPoint: .topLeading, endPoint: .bottomTrailing)) : AnyShapeStyle(visualColor(page.color)))
                if let image = backgroundImage {
                    Image(nsImage: image).resizable().scaledToFill().frame(width: proxy.size.width, height: proxy.size.height)
                        .clipped().opacity(Double(page.image_opacity)/100).allowsHitTesting(false)
                }
                ForEach(page.elements) { item in
                    let look = item.kind == "text" || item.id != selected ? item.normal : state == "selected" ? item.selected : state == "activated" ? item.activated : item.normal
                    if item.box.count == 4 {
                        Text(item.label).font(.system(size: Double(item.font_size)*scale))
                            .foregroundStyle(visualColor(look.text)).multilineTextAlignment(.leading)
                            .padding(.horizontal,item.kind == "button" ? 24*scale : 0)
                            .frame(width: max(1,Double(item.box[2])*scale),height: max(1,Double(item.box[3])*scale),alignment: item.kind == "button" ? .leading : .topLeading)
                            .background(item.kind == "button" ? visualColor(look.fill).opacity(Double(look.opacity)/100) : .clear)
                            .clipShape(RoundedRectangle(cornerRadius: Double(item.radius)*scale))
                            .overlay(RoundedRectangle(cornerRadius: Double(item.radius)*scale).stroke(selected == item.id && guides ? Color.orange : item.kind == "button" ? visualColor(look.border) : .clear,lineWidth: selected == item.id && guides ? 2 : 3*scale))
                            .position(x: Double(item.box[0]+item.box[2]/2)*scale,y: Double(item.box[1]+item.box[3]/2)*scale)
                            .contentShape(Rectangle())
                            .onTapGesture { select(item.id) }
                            .gesture(DragGesture(minimumDistance: 2).onChanged { event in
                                select(item.id)
                                if dragStart == nil { beginDrag(); dragStart = item.box }
                                guard let start = dragStart else { return }
                                let x = max(96,min(1824-start[2],start[0]+Int((event.translation.width/scale/8).rounded())*8))
                                let y = max(54,min(1026-start[3],start[1]+Int((event.translation.height/scale/8).rounded())*8))
                                move(item.id,x,y)
                            }.onEnded { _ in endDrag(); dragStart = nil })
                            .accessibilityLabel(item.label)
                    }
                }
                if guides {
                    Rectangle().stroke(.white.opacity(0.4),style: StrokeStyle(lineWidth: 1,dash: [4,4]))
                        .frame(width: proxy.size.width*0.9,height: proxy.size.height*0.9)
                        .offset(x: proxy.size.width*0.05,y: proxy.size.height*0.05).allowsHitTesting(false)
                }
            }.clipped()
                .dropDestination(for: String.self) { values, point in
                    guard let value = values.first, ["visual-button","visual-text"].contains(value) else { return false }
                    drop(value == "visual-button" ? "button" : "text",Int(point.x/scale),Int(point.y/scale)); return true
                }
        }.aspectRatio(16.0/9.0,contentMode: .fit)
            .task(id: page.image) { backgroundImage = page.image.isEmpty ? nil : NSImage(contentsOfFile: page.image) }
    }
}
#endif
