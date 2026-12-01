// SPDX-License-Identifier: GPL-3.0-or-later
import Foundation
import XCTest
@testable import StudioCore

final class SourceDiagnosticsTests: XCTestCase {
    func testYAMLTabsBDJAndExternalURLReportedWithExactLine() {
        let yaml = """
        engine: bdj
        end_mode: invalid
        main:
        \t- main
        """
        let diags = SourceDiagnostics.analyze(text: yaml, fileExtension: "yaml")
        XCTAssertTrue(diags.contains { $0.line == 1 && $0.severity == .error && $0.message.contains("BD-J") })
        XCTAssertTrue(diags.contains { $0.line == 2 && $0.severity == .error && $0.message.contains("end_mode") })
        XCTAssertTrue(diags.contains { $0.line == 4 && $0.severity == .error && $0.message.contains("tab") })
    }

    func testHTMLForbiddenTagHrefAndDuplicateID() {
        let html = """
        <button id="play" data-action="title:film1">Play</button>
        <button id="play" data-action="bogus:1">Play 2</button>
        <a href="other.html">Link</a>
        <script>alert(1)</script>
        """
        let diags = SourceDiagnostics.analyze(text: html, fileExtension: "html")
        XCTAssertTrue(diags.contains { $0.line == 2 && $0.severity == .warning && $0.message.contains("Duplicate id") })
        XCTAssertTrue(diags.contains { $0.line == 2 && $0.severity == .warning && $0.message.contains("data-action") })
        XCTAssertTrue(diags.contains { $0.line == 3 && $0.severity == .error && $0.message.contains("data-action") })
        XCTAssertTrue(diags.contains { $0.line == 4 && $0.severity == .error && $0.message.contains("script") })
    }

    func testCSSImportAnimationAndUnbalancedBrace() {
        let css = """
        @import url("other.css");
        .btn {
          transition: opacity 0.2s;
        """
        let diags = SourceDiagnostics.analyze(text: css, fileExtension: "css")
        XCTAssertTrue(diags.contains { $0.line == 1 && $0.severity == .error && $0.message.contains("@import") })
        XCTAssertTrue(diags.contains { $0.line == 3 && $0.severity == .warning && $0.message.contains("transition") })
        XCTAssertTrue(diags.contains { $0.line == 2 && $0.severity == .warning && $0.message.contains("Unclosed") })
    }

    func testInlineDraftRendererExpandsJinjaAndInlinesLocalCSSAndImages() throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }

        try ".bg { color: #fff; }".write(to: root.appendingPathComponent("style.css"), atomically: true, encoding: .utf8)
        let png = Data(base64Encoded: "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")!
        try png.write(to: root.appendingPathComponent("bg.png"))

        let html = """
        <link rel="stylesheet" href="style.css">
        <img src="bg.png">
        {% for song in songs %}<button id="b{{ song.number }}" data-action="title:{{ song.id }}">{{ song.name }}</button>{% endfor %}
        """
        let rendered = InlineDraftRenderer.render(html: html, sourceRoot: root, filmNames: ["Act One", "Act Two"], scale: 0.5)
        XCTAssertTrue(rendered.contains("<style>\n.bg { color: #fff; }\n</style>"))
        XCTAssertTrue(rendered.contains("data:image/png;base64,"))
        XCTAssertTrue(rendered.contains("Act One"))
        XCTAssertTrue(rendered.contains("Act Two"))
        XCTAssertTrue(rendered.contains("transform: scale(0.5)"))
        XCTAssertFalse(rendered.contains("{% for"))
    }
}
