// SPDX-License-Identifier: GPL-3.0-or-later
// Launch a separate opt-in Designer sheet with LaunchServices. No user draft is opened.
import AppKit
import Foundation
import Darwin

let arguments=CommandLine.arguments
guard arguments.count==3 else { fatalError("Usage: swift Native/test-keyboard-app.swift /path/App.app /new/report.json") }
let bundle=URL(fileURLWithPath:arguments[1]).standardizedFileURL
let report=URL(fileURLWithPath:arguments[2]).standardizedFileURL
guard !FileManager.default.fileExists(atPath:report.path) else { fatalError("Choose a new report file") }
let config=NSWorkspace.OpenConfiguration()
config.createsNewApplicationInstance=true;config.activates=true
config.environment=["OPENDISC_KEYBOARD_SMOKE_REPORT":report.path,"OPENDISC_KEYBOARD_SMOKE_QUIT":"1"]
var failure:Error?
var launched:NSRunningApplication?
NSWorkspace.shared.openApplication(at:bundle,configuration:config) { app,error in launched=app;failure=error }
let deadline=Date().addingTimeInterval(25)
while Date()<deadline && failure == nil && !FileManager.default.fileExists(atPath:report.path) {
    RunLoop.current.run(until:Date().addingTimeInterval(0.1))
}
if let failure { fputs("Launch failed: \(failure)\n",stderr);exit(1) }
guard let data=try? Data(contentsOf:report),let result=try? JSONSerialization.jsonObject(with:data) as? [String:Any] else {
    fputs("Keyboard report timed out; test pid=\(launched?.processIdentifier ?? 0)\n",stderr);exit(1)
}
print(String(decoding:data,as:UTF8.self))
exit(result["passed"] as? Bool == true ? 0 : 1)
