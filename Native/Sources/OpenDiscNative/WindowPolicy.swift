// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI
import AppKit

@MainActor final class StudioAppDelegate: NSObject, NSApplicationDelegate {
    weak var studio: Studio?
    func applicationWillFinishLaunching(_ notification: Notification) {
        // SwiftPM's bare executable can start with .prohibited: windows may
        // appear, but another app keeps keyboard input. Configure before launch.
        NSApp.setActivationPolicy(.regular)
    }
    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.setActivationPolicy(.regular)
        NSApp.activate()
    }
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        if let studio,let flush=studio.visualDesignerFlush {
            Task { @MainActor in
                let saved = await flush()
                sender.reply(toApplicationShouldTerminate:saved && studio.canClose())
            }
            return .terminateLater
        }
        return studio?.canClose() == false ? .terminateCancel : .terminateNow
    }
}

struct WindowPolicy: NSViewRepresentable {
    let studio: Studio
    @MainActor final class Coordinator: NSObject, NSWindowDelegate {
        let studio: Studio
        var previous: NSWindowDelegate?
        init(_ studio: Studio) { self.studio = studio }
        // SwiftUI owns the scene/window lifecycle delegate. Preserve every
        // callback except the explicit close check instead of replacing it.
        override func responds(to selector: Selector!) -> Bool { super.responds(to: selector) || previous?.responds(to: selector) == true }
        override func forwardingTarget(for selector: Selector!) -> Any? {
            previous?.responds(to: selector) == true ? previous : super.forwardingTarget(for: selector)
        }
        func windowShouldClose(_ sender: NSWindow) -> Bool {
            studio.canClose() && previous?.windowShouldClose?(sender) != false
        }
    }
    final class Host: NSView {
        weak var coordinator: Coordinator?
        override func viewDidMoveToWindow() {
            super.viewDidMoveToWindow()
            if let window, let coordinator, window.delegate !== coordinator {
                coordinator.previous = window.delegate
                window.delegate = coordinator
                DispatchQueue.main.async { [weak window] in
                    guard let window else { return }
                    NSApp.setActivationPolicy(.regular)
                    NSApp.activate()
                    window.makeKeyAndOrderFront(nil)
                }
            }
        }
    }
    func makeCoordinator() -> Coordinator { Coordinator(studio) }
    func makeNSView(context: Context) -> Host { let host = Host(); host.coordinator = context.coordinator; return host }
    func updateNSView(_ view: Host, context: Context) {}
}
#endif
