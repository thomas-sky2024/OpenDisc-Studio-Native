import Foundation
import XCTest
@testable import StudioCore

final class RLESliceTests: XCTestCase {
    func testNonzeroDataIndicesPreserveExactRLE() throws {
        let source = Data([255, 0, 0, 7, 7]).dropFirst()
        let expected = Data([0, 2, 0, 0, 0, 0x82, 7, 0, 0])
        XCTAssertEqual(try GraphicsRLE.encode(source, width: 2, height: 2), expected)
        var encoded = Data([255]); encoded.append(expected)
        XCTAssertEqual(try GraphicsRLE.decode(encoded.dropFirst(), width: 2, height: 2), Data([0, 0, 7, 7]))
    }
}
