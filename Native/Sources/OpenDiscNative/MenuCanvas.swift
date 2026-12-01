// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI
import AppKit
import StudioCore

struct CompiledCanvas: View {
    let image: NSImage
    let preview: URL
    let root: URL?
    let page: CompiledMenuModel.Page?
    let canEdit: Bool
    let apply: (CompiledMenuModel.Page, String, [Int]) -> Void
    let activate: (String) -> Void
    var locateInSource: ((CompiledMenuModel.Page, String) -> Void)? = nil
    @State private var selected: String?
    @State private var layout = false
    @State private var safe = true
    @State private var bounds = true
    @State private var box = [0, 0, 100, 40]
    @State private var state = "selected"

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Toggle("Layout", isOn: $layout).toggleStyle(.checkbox)
                Toggle("Bounds", isOn: $bounds).toggleStyle(.checkbox)
                Toggle("Title safe", isOn: $safe).toggleStyle(.checkbox)
                Spacer()
            }.font(.caption)
            GeometryReader { proxy in
                let w = min(proxy.size.width, proxy.size.height * 16/9), h = w * 9/16
                ZStack(alignment: .topLeading) {
                    Rectangle().fill(Color(white: 0.16))
                    if layout, let page {
                        if let background = page.background.flatMap(asset) { Image(nsImage: background).resizable().frame(width: w, height: h) }
                        ForEach(page.buttons) { b in
                            let bBox = selected == b.id ? box : b.box
                            if bBox.count == 4, let art = b.images?[selected == b.id ? state : "normal"].flatMap(asset) {
                                Image(nsImage: art).resizable().frame(width: Double(bBox[2])*w/1920, height: Double(bBox[3])*h/1080)
                                    .position(x: (Double(bBox[0])+Double(bBox[2])/2)*w/1920, y: (Double(bBox[1])+Double(bBox[3])/2)*h/1080)
                                    .allowsHitTesting(false)
                            }
                        }
                    } else {
                        Image(nsImage: image).resizable().frame(width: w, height: h)
                    }
                    if safe { Rectangle().stroke(.white.opacity(0.5), style: StrokeStyle(lineWidth: 1, dash: [4, 4])).frame(width: w*0.9, height: h*0.9).offset(x: w*0.05, y: h*0.05).allowsHitTesting(false) }
                    if let page {
                        ForEach(page.buttons) { b in
                            let rect = selected == b.id && layout ? box : b.box
                            if rect.count == 4 {
                                Rectangle().fill(Color.accentColor.opacity(selected == b.id && bounds ? 0.12 : 0.001))
                                    .overlay(Rectangle().stroke(bounds ? (selected == b.id ? Color.orange : Color.accentColor) : .clear, lineWidth: selected == b.id ? 2 : 1))
                                    .frame(width: Double(rect[2])*w/1920, height: Double(rect[3])*h/1080)
                                    .position(x: (Double(rect[0])+Double(rect[2])/2)*w/1920, y: (Double(rect[1])+Double(rect[3])/2)*h/1080)
                                    .onTapGesture { select(b.id) }
                                    .gesture(DragGesture(minimumDistance: 2).onChanged { event in
                                        guard layout, canEdit else { return }
                                        if selected != b.id { select(b.id) }
                                        // Translate from the compiled box; no cumulative drift.
                                        box = b.box
                                        box[0] = max(0, min(1920-box[2], b.box[0]+Int((event.translation.width*1920/w/8).rounded())*8))
                                        box[1] = max(0, min(1080-box[3], b.box[1]+Int((event.translation.height*1080/h/8).rounded())*8))
                                    })
                                    .accessibilityLabel(b.label).accessibilityAddTraits(.isButton)
                            }
                        }
                    }
                }.frame(width: w, height: h).clipped().frame(maxWidth: .infinity, maxHeight: .infinity)
            }.aspectRatio(16.0/9.0, contentMode: .fit).frame(minHeight: 140).background(.black)
            Text(layout ? "Source raster · pre-quantization · drag on 8 px grid" : preview.lastPathComponent == "hdmv-preview.png" ? "Decoded HDMV · compiled default state" : "Chromium render · pre-quantization")
                .font(.caption2).foregroundStyle(.secondary)
            if let page {
                Picker("Layer", selection: Binding(get: { selected ?? page.default ?? page.buttons.first?.id ?? "" }, set: { select($0) })) {
                    ForEach(page.buttons) { Text($0.label.isEmpty ? $0.id : $0.label).tag($0.id) }
                }
                if let b = page.buttons.first(where: { $0.id == selected }) {
                    HStack {
                        Text(b.action).font(.caption.monospaced()).textSelection(.enabled)
                        Spacer()
                        if let locateInSource, page.source_file != nil {
                            Button("Find in Source") { locateInSource(page, b.id) }.controlSize(.small)
                        }
                    }
                    if layout {
                        HStack {
                            ForEach(0..<4) { i in
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(["X", "Y", "Width", "Height"][i]).font(.caption2).foregroundStyle(.secondary)
                                    TextField("", value: Binding(get: { box[i] }, set: { value in
                                        box[i] = value
                                        box[2] = min(1920, max(8, box[2])); box[3] = min(1080, max(8, box[3]))
                                        box[0] = min(1920-box[2], max(0, box[0])); box[1] = min(1080-box[3], max(0, box[1]))
                                    }), format: .number).textFieldStyle(.roundedBorder)
                                }
                            }
                        }.disabled(!canEdit)
                        HStack {
                            Picker("State", selection: $state) { ForEach(["normal", "selected", "activated"], id: \.self) { Text($0).tag($0) } }.labelsHidden()
                            Button("Apply to HTML") { apply(page, b.id, box) }.disabled(!canEdit || page.source_file == nil)
                        }
                    }
                }
                HStack(spacing: 8) {
                    ForEach([("left", "arrow.left"), ("up", "arrow.up"), ("down", "arrow.down"), ("right", "arrow.right")], id: \.0) { direction, icon in
                        Button { remote(direction) } label: { Image(systemName: icon) }.help(direction.capitalized)
                    }
                    Button("Activate") { if let b = page.buttons.first(where: { $0.id == selected }) { state = "activated"; activate(b.action) } }
                }.controlSize(.small)
            }
        }.onAppear { select(page?.default ?? page?.buttons.first?.id) }
    }
    private func select(_ id: String?) {
        selected = id; state = "selected"
        if let b = page?.buttons.first(where: { $0.id == id }), b.box.count == 4 { box = b.box }
    }
    private func remote(_ direction: String) {
        guard let page, let id = selected ?? page.default ?? page.buttons.first?.id else { return }
        select(NativeMenuNavigation.links(for: page.buttons)[id]?[direction] ?? id)
    }
    private func asset(_ path: String) -> NSImage? {
        guard let root else { return nil }
        let url = root.appendingPathComponent(path).resolvingSymlinksInPath()
        guard url.path.hasPrefix(root.resolvingSymlinksInPath().path + "/"),
              ((try? url.resourceValues(forKeys: [.fileSizeKey]).fileSize) ?? Int.max) <= 32*1024*1024 else { return nil }
        return NSImage(contentsOf: url)
    }
}
#endif
