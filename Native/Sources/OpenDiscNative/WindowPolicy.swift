// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI
import AppKit

@MainActor final class StudioAppDelegate: NSObject, NSApplicationDelegate {
    weak var studio: Studio?
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        studio?.canClose() == false ? .terminateCancel : .terminateNow
    }
}

struct WindowPolicy: NSViewRepresentable {
    let studio: Studio
    @MainActor final class Coordinator: NSObject, NSWindowDelegate {
        let studio: Studio
        init(_ studio: Studio) { self.studio = studio }
        func windowShouldClose(_ sender: NSWindow) -> Bool { studio.canClose() }
    }
    final class Host: NSView {
        weak var coordinator: Coordinator?
        override func viewDidMoveToWindow() {
            super.viewDidMoveToWindow()
            window?.delegate = coordinator
        }
    }
    func makeCoordinator() -> Coordinator { Coordinator(studio) }
    func makeNSView(context: Context) -> Host { let host = Host(); host.coordinator = context.coordinator; return host }
    func updateNSView(_ view: Host, context: Context) {}
}
#endif
