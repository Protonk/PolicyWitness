// Constructed equipment and transport text comparisons for the 0.3.9
// evidence-loss review. replay.py places this file at
// Tests/PWRunnerCoreTests/main.swift in a copy of runner/Sources and
// runner/Package.swift and runs it with -DPW_UNIT_TEST_CONTEXT.
//
// Production code builds every recorded field: request decoding and admission,
// equipment binding and inventory decoding, the equipment and transport error
// constructors, preparation-refusal assembly, host reporting validation, the
// porcelain reply writer and the client capture writer. The constructed inputs
// are the controlled static-signature call (the seam ActorEquipmentTests uses),
// the fixture bundle, the error values handed to the constructors, and, for
// the receiver and identical-text cases, a single replaced error field.
import CryptoKit
import Foundation
@testable import PWRunnerCore

let output = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
try FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)

func sha256(_ data: Data) -> String { SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined() }
func hexUTF8(_ text: String) -> String { text.utf8.map { String(format: "%02x", $0) }.joined() }

/// A Swift error whose description is the supplied text. At inventory_decode
/// the production constructor keeps String(describing:) as the only message.
struct TextError: Error, CustomStringConvertible { var description: String }

let request = """
{"contract":"\(PWBuildContext.contract)","specimen_id":"equipment-text",
 "actors":[{"actor_id":"A","sandbox":{"mode":"unapplied"}}],
 "phases":[{"phase_id":"p1","actor_id":"A","actions":[{"step_id":"s1",
   "extension":{"operation":"issue","family":"file","authority":"read","target":"/etc/hosts","token_ref":"t1"}}]}]}
"""
let parsed = try pwRunnerDecodeJSON(PWRunnerRunSpec.self, from: Data(request.utf8))
let emptyXML = try ActorEquipmentSystem.xml([:])

/// The packaged layout ActorEquipmentTests builds, with an optional extra
/// top-level inventory key. Only the controlled signature call is substituted.
func bundle(extraKey: String?) throws -> URL {
    let root = FileManager.default.temporaryDirectory.appendingPathComponent("pw-evidence-loss-\(UUID().uuidString).xpc")
    let macos = root.appendingPathComponent("Contents/MacOS"), resources = root.appendingPathComponent("Contents/Resources")
    try FileManager.default.createDirectory(at: macos, withIntermediateDirectories: true)
    try FileManager.default.createDirectory(at: resources, withIntermediateDirectories: true)
    var rows: [[String: Any]] = []
    for (role, name) in [("selected", "pw-probe-runner"), ("unentitled", "pw-probe-runner-unentitled")] {
        let bytes = Data(name.utf8), file = macos.appendingPathComponent(name)
        try bytes.write(to: file)
        try FileManager.default.setAttributes([.posixPermissions: 0o755], ofItemAtPath: file.path)
        rows.append(["role": role, "relative_path": "Contents/MacOS/" + name, "sha256": sha256(bytes),
            "cdhash": String(repeating: "a", count: 40), "identifier": "controlled-worker", "team_id": "TEAM",
            "entitlements_xml": emptyXML])
    }
    var inventory: [String: Any] = ["schema_version": 1, "contract": PWBuildContext.contract,
        "worker_identity": PWShmLayout.abiIdentityHex, "unsigned_worker_sha256": String(repeating: "b", count: 64), "workers": rows]
    if let extraKey { inventory[extraKey] = 1 }
    try JSONSerialization.data(withJSONObject: inventory).write(to: resources.appendingPathComponent("worker-equipment.json"))
    return root
}

func signed(_ url: URL) -> ActorCodeInspection {
    ActorCodeInspection(code: ActorSignedCode(path: url.resolvingSymlinksInPath().path,
        cdhash: Data(repeating: 0xaa, count: 20), identifier: "controlled-worker", teamID: "TEAM",
        entitlements: [:], entitlementsXML: emptyXML), verificationStatus: 0)
}

/// Production preparation and refusal assembly for one fixture bundle.
func preparationReply(extraKey: String? = nil, selectedFailure: Error? = nil) throws -> PWRunnerRunResult {
    let root = try bundle(extraKey: extraKey)
    defer { try? FileManager.default.removeItem(at: root) }
    let calls = ActorEquipmentCalls(inspectStatic: { url in
        // Production inspectStatic reports a failed signing-information read
        // with verification status 0, reason entitlements_unreadable and the
        // constructor's signing_information diagnostic.
        if let selectedFailure, url.lastPathComponent == "pw-probe-runner" {
            return ActorCodeInspection(verificationStatus: 0, reason: "entitlements_unreadable",
                error: ActorEquipmentSystem.error("signing_information", selectedFailure))
        }
        return signed(url)
    })
    return CWorkerOrchestrator.run(parsed: parsed, policyHash: Data(), bundleId: "constructed",
        workerExecutablePath: "/constructed/unused-worker", validatorExecutablePath: "/constructed/unused-validator",
        equipmentBundleURL: root, equipmentCalls: calls)
}

func grantedCapture() -> PWRunnerClientCapture {
    var capture = PWRunnerClientCapture(started_continuous_ns: 1_000_000_000,
        deadline_continuous_ns: 61_000_000_000, ended_continuous_ns: 1_005_000_000, timeout_ms: 60_000)
    capture.attempts = [PWRunnerAcquisitionAttempt(ordinal: 1, attempt_id: "11111111-1111-4111-8111-111111111111",
        started_elapsed_ms: 0, ended_elapsed_ms: 1, outcome: "granted",
        control: PWRunnerControlObservation(Data(repeating: 0xaa, count: 200), admitted: PWRunnerControlReply(
            status: "granted", host_pid: 42, host_instance: "22222222-2222-4222-8222-222222222222", lease_ms: 5000)))]
    capture.acquisition_stop = "granted"
    capture.submission = PWRunnerSubmission(state: "invoked", invoked_elapsed_ms: 2)
    return capture
}

func errorJSON(_ error: PWRunnerEquipmentError?) -> Any {
    guard let error else { return NSNull() }
    return ["operation": error.operation, "domain": error.domain as Any? ?? NSNull(), "code": error.code as Any? ?? NSNull(),
            "message_utf8_bytes": error.message?.utf8.count as Any? ?? NSNull(),
            "message_sha256": error.message.map { sha256(Data($0.utf8)) } as Any? ?? NSNull(),
            "domain_utf8_bytes": error.domain?.utf8.count as Any? ?? NSNull()]
}

var cases: [[String: Any]] = []

func record(_ id: String, form: String, input: [String: Any], reply: PWRunnerRunResult, writer: String = "host") throws {
    var validation: Any = NSNull()
    do { try reply.validateForReporting() } catch { validation = (error as? PWRunnerReportingValidationError)?.message ?? "\(error)" }
    let frame = writer == "host" ? pwRunnerPorcelainReplyData(reply) : try pwPorcelainEncode(reply)
    var capture = grantedCapture()
    capture.terminal = "runner_reply"
    capture.runner_reply = PWRunnerReplyCapture(frame)
    let client = try pwRunnerEncodeClientCapture(capture)
    try client.write(to: output.appendingPathComponent("\(id).client"))
    cases.append(["id": id, "form": form, "input": input, "writer": writer,
        "host_validation": validation, "host_frame_bytes": frame.count, "host_frame_sha256": sha256(frame),
        "client_stdout_sha256": sha256(client),
        "constructed_inventory_error": errorJSON(reply.equipment_inventory?.error),
        "constructed_binding_errors": (reply.equipment_bindings ?? []).map { errorJSON($0.error) }])
}

func recordTransport(_ id: String, input: [String: Any], failure: NSError) throws {
    var capture = grantedCapture()
    // The session's submission-stage connection failure: stage, reason and
    // fallback message as PWRunnerClientSession.connectionFailed supplies them.
    let error = PWRunnerTransportError(stage: "submission", reason: "xpc_error", message: "XPC call failed", error: failure)
    capture.terminal = "xpc_error"; capture.error = error
    let client = try pwRunnerEncodeClientCapture(capture)
    try client.write(to: output.appendingPathComponent("\(id).client"))
    cases.append(["id": id, "form": "transport", "input": input, "writer": "client",
        "client_stdout_sha256": sha256(client),
        "constructed_transport_error": ["domain": error.domain as Any? ?? NSNull(), "code": error.code as Any? ?? NSNull(),
            "domain_truncated": error.domain_truncated, "message_utf8_bytes": error.message.utf8.count,
            "message_sha256": sha256(Data(error.message.utf8)), "message_truncated": error.message_truncated]])
}

// The decoder's message is unknownField([RequestKey(stringValue: "<key>", intValue: nil)]).
// Measure its fixed overhead from the production decoder instead of assuming it.
func decoderDescription(_ key: String) -> String {
    let json = try! JSONSerialization.data(withJSONObject: [key: 1])
    do { _ = try ActorEquipmentManifest.decode(json, expectedIdentity: Data(repeating: 0, count: 32)); return "" }
    catch { return String(describing: error) }
}
let overhead = decoderDescription("k").utf8.count - 1
let marker = "QZXQZX"
let keyPrefixBytes = decoderDescription(marker).components(separatedBy: marker)[0].utf8.count
precondition(decoderDescription("kk").utf8.count == overhead + 2, "decoder message is not linear in the key")

// 1. Message-only inventory error through the production decoder.
let exactKey = String(repeating: "k", count: 1024 - overhead)
let longerKey = String(repeating: "k", count: 2048)
let multibyteKey = String(repeating: "k", count: 1023 - keyPrefixBytes) + "é" + String(repeating: "k", count: 16)
for (id, key) in [("message-only-decoder-exact", exactKey), ("message-only-decoder-longer", longerKey),
                  ("message-only-decoder-multibyte", multibyteKey)] {
    let description = decoderDescription(key)
    try record(id, form: "message-only", input: ["path": "actual inventory decoder, unknown top-level key",
        "key_utf8_bytes": key.utf8.count, "description_utf8_bytes": description.utf8.count,
        "description_sha256": sha256(Data(description.utf8)),
        "description_bytes_1020_to_1027_hex": Data(description.utf8.dropFirst(1020).prefix(8)).map { String(format: "%02x", $0) }.joined(),
        "description_first_1024_sha256": sha256(Data(description.utf8.prefix(1024)))],
        reply: try preparationReply(extraKey: key))
}

// 2. Message-only identical-text pair: the decoder's message always ends with
// its closing suffix, so the pair is built by the production constructor and
// replaces the decoder's inventory error in the same production reply.
let ascii1024 = String(repeating: "m", count: 1024)
for (id, text) in [("message-only-constructor-exact", ascii1024),
                   ("message-only-constructor-longer", ascii1024 + " and a tail the host does not retain")] {
    var reply = try preparationReply(extraKey: "zz-unknown")
    reply.equipment_inventory!.error = ActorEquipmentSystem.error("inventory_decode", TextError(description: text))
    try record(id, form: "message-only", input: ["path": "production constructor at inventory_decode, replacing the decoder error",
        "description_utf8_bytes": text.utf8.count, "description_sha256": sha256(Data(text.utf8))], reply: reply)
}

// 3. NSError at static signing-information readback of the packaged selected worker.
func described(_ text: String?, domain: String = "PWEvidenceLossDomain", code: Int = 4) -> NSError {
    NSError(domain: domain, code: code, userInfo: text.map { [NSLocalizedDescriptionKey: $0] } ?? [:])
}
let nsTexts: [(String, String)] = [
    ("native-exact", String(repeating: "A", count: 1024)),
    ("native-longer", String(repeating: "A", count: 1024) + " and a tail the host does not retain"),
    ("native-multibyte", String(repeating: "A", count: 1023) + "é" + String(repeating: "A", count: 16)),
    ("native-combining", String(repeating: "A", count: 1022) + "e\u{301}" + String(repeating: "A", count: 16)),
]
for (id, text) in nsTexts {
    try record(id, form: "native", input: ["path": "controlled static inspection, production constructor",
        "domain": "PWEvidenceLossDomain", "code": 4, "description_utf8_bytes": text.utf8.count,
        "description_sha256": sha256(Data(text.utf8)), "description_tail_hex": hexUTF8(String(text.dropFirst(1020)))],
        reply: try preparationReply(selectedFailure: described(text)))
    try recordTransport("transport-" + id.dropFirst("native-".count), input: ["domain": "PWEvidenceLossDomain", "code": 4,
        "description_utf8_bytes": text.utf8.count, "description_sha256": sha256(Data(text.utf8))], failure: described(text))
}

// 4. Two domains sharing a 128-byte prefix, with the same code and operation.
let domainPrefix = "com.example.policywitness.evidence-loss." + String(repeating: "d", count: 128 - 40)
precondition(domainPrefix.utf8.count == 128)
for (suffix, message) in [("alpha", "constructed fixed message"), ("beta", "constructed fixed message"),
                          ("alpha", nil), ("beta", nil)] {
    let domain = domainPrefix + "." + suffix, id = "domain-\(suffix)" + (message == nil ? "-synthesized" : "")
    try record(id, form: "native", input: ["path": "controlled static inspection, production constructor",
        "domain": domain, "domain_utf8_bytes": domain.utf8.count, "code": 17,
        "localized_description": message as Any? ?? NSNull()],
        reply: try preparationReply(selectedFailure: described(message, domain: domain, code: 17)))
    if message != nil {
        try recordTransport("transport-" + id, input: ["domain": domain, "code": 17, "localized_description": message!],
            failure: described(message, domain: domain, code: 17))
    }
}

// 5. Receivers given an already-overlong field, one field at a time. The host
// writer validates before encoding; the unvalidated frame reaches the
// controller directly through the same porcelain encoder.
for (id, mutate) in [("receiver-message-1025", { (e: inout PWRunnerEquipmentError) in e.message = String(repeating: "A", count: 1025) }),
                     ("receiver-domain-129", { (e: inout PWRunnerEquipmentError) in e.domain = String(repeating: "d", count: 129) })] {
    var reply = try preparationReply(selectedFailure: described(String(repeating: "A", count: 1024)))
    mutate(&reply.equipment_bindings![0].error!)
    let input: [String: Any] = ["path": "native-exact reply with equipment_bindings[0].error replaced",
        "message_utf8_bytes": reply.equipment_bindings![0].error!.message!.utf8.count,
        "domain_utf8_bytes": reply.equipment_bindings![0].error!.domain!.utf8.count]
    try record(id, form: "receiver", input: input, reply: reply)
    try record(id + "-unvalidated", form: "receiver", input: input, reply: reply, writer: "porcelain_encode")
}
do {
    var reply = try preparationReply(extraKey: "zz-unknown")
    reply.equipment_inventory!.error!.message = String(repeating: "m", count: 1025)
    let input: [String: Any] = ["path": "message-only inventory reply with equipment_inventory.error.message replaced",
        "message_utf8_bytes": 1025]
    try record("receiver-inventory-message-1025", form: "receiver", input: input, reply: reply)
    try record("receiver-inventory-message-1025-unvalidated", form: "receiver", input: input, reply: reply,
        writer: "porcelain_encode")
}

let manifest: [String: Any] = ["contract": PWBuildContext.contract, "decoder_overhead_utf8_bytes": overhead,
    "decoder_key_offset_utf8_bytes": keyPrefixBytes, "cases": cases]
try JSONSerialization.data(withJSONObject: manifest, options: [.prettyPrinted, .sortedKeys])
    .write(to: output.appendingPathComponent("swift.json"))
print("wrote \(cases.count) cases")
