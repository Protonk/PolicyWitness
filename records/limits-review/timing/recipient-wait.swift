// Run as PWRunnerCoreTests/main.swift in a disposable copy of the Swift package.
import Foundation
@testable import PWRunnerCore

for acknowledge in [true, false] {
    let token = AuthorityPlanToken(index: 0, actorIndex: 0, slot: 0, lastUseSlot: 1, outboundPosition: 0)
    let delivery = AuthorityPlanDelivery(index: 0, tokenIndex: 0, sourceActorIndex: 0,
        recipientActorIndex: 1, slot: 1, inboundPosition: 0)
    let plan = AuthorityPlan(tokens: [token], deliveries: [delivery],
        inboundCounts: [0, 1], outboundCounts: [1, 0])
    let host = AuthorityCustody(plan: plan, actorCount: 2, calls: ChildProcessCalls())
    defer { host.finish() }
    precondition(host.setupFailure == nil)
    // Begin at an already held, framed payload. No native grant is needed to check the wait.
    let payload: [UInt8] = [120, 0]
    payload.withUnsafeBufferPointer { host.tokens[0].accept(from: $0.baseAddress!, length: 1) }
    let transfer = host.regions[0].transfer(0)!
    let inbound = host.regions[1].inbound(0)!
    writeU32(transfer, offset: PWAuthorityLayout.transferOperationOffset, 2)
    storeRelease(transfer, offset: PWAuthorityLayout.transferRequestOffset, 1)
    host.service(active: 0, phaseIndex: 0, waitAllowanceMs: 10) { actor in
        precondition(actor == 1)
        if acknowledge && loadAcquire(inbound, offset: PWAuthorityLayout.slotCommittedOffset) == 1 {
            storeRelease(inbound, offset: PWAuthorityLayout.slotAcknowledgedOffset, PWAuthorityAck.accepted)
        }
        return true
    }
    precondition(host.transfers.count == 1)
    let observation = host.transfers[0]
    let wait = observation.recipientWait!
    let answer = acknowledge ? PWTransferAck.delivered : PWTransferAck.recipientTimeout
    precondition(wait.budget_ms == 10 && wait.stop == (acknowledge ? "acknowledged" : "deadline"))
    precondition(observation.copyStatus == "copied" && observation.recipientAcknowledged == acknowledge)
    precondition(observation.acknowledgement == answer)
    precondition(loadAcquire(transfer, offset: PWAuthorityLayout.transferAckOffset) == answer)
    print("recipient_ack=\(acknowledge) wait=\(wait.stop) budget_ms=\(wait.budget_ms) host_answer=\(answer)")
}
