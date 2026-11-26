// SPDX-License-Identifier: GPL-3.0-or-later
#if os(macOS)
import SwiftUI
import AppKit
import WebKit
import CryptoKit
import StudioCore

/// Non-interactive draft only. No scripts, filesystem access, or remote navigation.
struct DraftWebView: NSViewRepresentable {
    let html: String
    final class Coordinator: NSObject, WKNavigationDelegate {
        var last: String?; var initial = true
        func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy)->Void) {
            if initial && action.navigationType == .other && action.request.url?.absoluteString == "about:blank" { initial=false; decisionHandler(.allow) } else { decisionHandler(.cancel) }
        }
    }
    func makeCoordinator()->Coordinator { Coordinator() }
    func makeNSView(context: Context)->WKWebView {
        let cfg=WKWebViewConfiguration(); cfg.websiteDataStore = .nonPersistent();cfg.defaultWebpagePreferences.allowsContentJavaScript=false
        let v=WKWebView(frame:.zero,configuration:cfg);v.navigationDelegate=context.coordinator;return v
    }
    func updateNSView(_ v: WKWebView,context:Context){
        guard context.coordinator.last != html else{return};context.coordinator.last=html;context.coordinator.initial=true
        let policy="<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:; base-uri 'none'; form-action 'none'\">"
        v.loadHTMLString("<!doctype html><html><head>"+policy+"</head><body>"+html+"</body></html>",baseURL:nil)
    }
}
struct NativeWaveform: View {
    let overview: PCMOverview
    var body: some View { VStack(alignment:.leading){Text("\(overview.frames) sample frames · \(overview.seconds,format:.number.precision(.fractionLength(2))) s · \(overview.sectorAligned ? "Sector aligned" : "Not sector aligned")").font(.caption)
        Canvas{ctx,size in
            for (channel,values) in [overview.left,overview.right].enumerated(){
                let mid=size.height*(channel==0 ? 0.25 : 0.75);var path=Path();let dx=size.width/Double(max(1,values.count));for (i,v) in values.enumerated(){let x=Double(i)*dx+dx/2,amp=v*size.height*0.23;path.move(to:CGPoint(x:x,y:mid-amp));path.addLine(to:CGPoint(x:x,y:mid+amp))};ctx.stroke(path,with:.color(.accentColor),lineWidth:1)
            }
        }.frame(height:96).background(Color.secondary.opacity(0.12))
    } }
}
/// Hash an arbitrary file without loading it entirely into memory.
func nativeSHA256(_ file: URL) throws -> String {
    let handle=try FileHandle(forReadingFrom:file);defer{try? handle.close()};var hash=SHA256()
    while let chunk=try handle.read(upToCount:1024*1024), !chunk.isEmpty {try Task.checkCancellation();hash.update(data:chunk)}
    return hash.finalize().map{String(format:"%02x",$0)}.joined()
}
#endif
