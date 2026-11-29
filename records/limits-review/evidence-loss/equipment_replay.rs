
// Appended by records/limits-review/evidence-loss/replay.py to an exported copy
// of controller/src/run_flow.rs. It reads the client stdout frames written by
// equipment-text.swift through production stdout admission, reply admission,
// execution diagnostics and envelope rendering, as cmd_run does after the
// client returns. The client process, XPC delivery and fallback compilation
// are not exercised.
#[cfg(test)]
mod evidence_loss_replay {
    use super::*;

    #[test]
    #[ignore = "reads frames from PW_EVIDENCE_LOSS_FRAMES"]
    fn equipment_text_frames_reach_saved_envelopes() {
        let directory = PathBuf::from(std::env::var("PW_EVIDENCE_LOSS_FRAMES").unwrap());
        let manifest: Value =
            serde_json::from_slice(&std::fs::read(directory.join("swift.json")).unwrap()).unwrap();
        let mut rows = Vec::new();
        for case in manifest["cases"].as_array().unwrap() {
            let id = case["id"].as_str().unwrap();
            let stdout = std::fs::read(directory.join(format!("{id}.client"))).unwrap();
            let (client, reply) = crate::runner_client::test_parse_client_stdout(&stdout);
            let specimen = Specimen::unavailable(
                Some("/constructed/request.json".into()),
                HostFacts {
                    macos_version: Some("constructed".into()),
                    macos_build: Some("constructed".into()),
                    kernel_release: Some("constructed".into()),
                    arch: Some("arm64".into()),
                },
                "constructed evidence-loss replay: no runner was selected",
            );
            let timeout = Some(Timeout::Run.default_ms());
            let output = match admit_reply(&client, reply.as_ref()) {
                ReplyAdmission::Admitted => {
                    let (selection, error, data) =
                        execution_parts(complete_execution(ExecutionData {
                            specimen,
                            policy_check: None,
                            actor_policy_checks: None,
                            timeout_ms: timeout,
                            runner_client: Some(client),
                            runner_result: reply,
                            request_failure: None,
                        }));
                    envelope(&selection, error, &data).unwrap()
                }
                ReplyAdmission::Refused { refusal, error } => envelope(
                    &select(&Disposition::AdmissionRefusal(refusal)),
                    Some(error),
                    &execution_only(specimen, timeout, Some(client), reply),
                )
                .unwrap(),
                ReplyAdmission::DeliveryFailed(error) => envelope(
                    &select(&Disposition::ToolFailure),
                    Some(error),
                    &execution_only(specimen, timeout, Some(client), reply),
                )
                .unwrap(),
            };
            std::fs::write(directory.join(format!("{id}.envelope.json")), &output.text).unwrap();
            rows.push(serde_json::json!({"id": id, "exit_code": output.exit_code}));
        }
        std::fs::write(
            directory.join("rust.json"),
            serde_json::to_vec_pretty(&serde_json::json!({"cases": rows})).unwrap(),
        )
        .unwrap();
    }
}
