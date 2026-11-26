import Foundation
import XCTest
@testable import StudioCore
final class PCMTests:XCTestCase {
    func fixture(rate: UInt32=44100) throws -> URL {
        var d=Data();func tag(_ s:String){d.append(contentsOf:s.utf8)};func n(_ v:UInt32,_ count:Int){for i in 0..<count{d.append(UInt8(truncatingIfNeeded:v >> (8*i)))}}
        let size:UInt32=2352;tag("RIFF");n(36+size,4);tag("WAVE");tag("fmt ");n(16,4);n(1,2);n(2,2);n(rate,4);n(rate*4,4);n(4,2);n(16,2);tag("data");n(size,4);for _ in 0..<588{n(32768,2);n(16384,2)}
        let url=FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString+".wav");try d.write(to:url);return url
    }
    func testPCM()throws{let p=try fixture();defer{try? FileManager.default.removeItem(at:p)};let a=try NativePCM.analyze(p,bins:12);XCTAssertEqual(a.frames,588);XCTAssertTrue(a.sectorAligned);XCTAssertEqual(a.left,Array(repeating:1,count:12));XCTAssertEqual(a.right,Array(repeating:0.5,count:12))}
    func testWrongRate()throws{let p=try fixture(rate:48000);defer{try? FileManager.default.removeItem(at:p)};XCTAssertThrowsError(try NativePCM.analyze(p))}
}
