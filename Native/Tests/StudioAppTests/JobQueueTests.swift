#if os(macOS)
import Foundation
import XCTest
@testable import OpenDiscNative

final class JobQueueTests: XCTestCase {
    @MainActor func testFIFOFailureAndRemoval() async {
        let studio = Studio(), finished = expectation(description: "Last job finished")
        var successes: [String] = []
        studio.runNative(name: "First", operation: { Thread.sleep(forTimeInterval: 0.05); return "one" }) { successes.append($0) }
        studio.runNative(name: "Failure", operation: { throw NSError(domain: "test", code: 1) })
        studio.runNative(name: "Removed", operation: { "never" }) { successes.append($0) }
        let remove = studio.pendingJobs.last!.id; studio.removeQueued(remove)
        studio.runNative(name: "Last", operation: { "two" }) { successes.append($0); finished.fulfill() }
        await fulfillment(of: [finished], timeout: 5)
        XCTAssertEqual(successes, ["one", "two"])
        XCTAssertEqual(studio.jobs.map(\.state), ["Completed", "Failed", "Removed", "Completed"])
        XCTAssertFalse(studio.busy)
    }
    @MainActor func testCancelNativeJobThenContinueQueue() async {
        let studio = Studio(), started = expectation(description: "Job started"), finished = expectation(description: "Queue continued")
        studio.runNative(name: "Cancel", operation: {
            started.fulfill()
            while true { try Task.checkCancellation(); Thread.sleep(forTimeInterval: 0.01) }
        })
        studio.runNative(name: "Next", operation: { "next" }) { _ in finished.fulfill() }
        await fulfillment(of: [started], timeout: 5); studio.cancelCurrentJob()
        await fulfillment(of: [finished], timeout: 5)
        XCTAssertEqual(studio.jobs.map(\.state), ["Cancelled", "Completed"])
        XCTAssertFalse(studio.busy)
    }
}
#endif
