//! External runner management commands.
//!
//! These subcommands install, verify, and list external runners in the local
//! registry. They also generate launchd plists to register Mach services.

use serde::Serialize;
use serde_json::{Value, json};
use std::collections::BTreeMap;
use std::ffi::OsString;
use std::path::{Path, PathBuf};

use crate::app_layout::{BUNDLE_UNENTITLED_WORKER_REL, BUNDLE_VALIDATOR_REL, BUNDLE_WORKER_REL};
use crate::bundle::read_bundle_info;
use crate::interface::run_args::Timeout;
use crate::interface::runner::{InstallOption, Removal, RunnerForm, Selector};
use crate::interface::runner_kind::Reader;
use crate::json_contract;
use crate::porcelain_records::PWRunnerRunResult;
use crate::runner_client::{RunnerClientRun, run_pw_runner_client};
use crate::runner_manager::{
    self, RunnerKind, RunnerOwnership, RunnerRecord, RunnerRegistry, RunnerScope, RunnerState,
};
use crate::runner_select::{RunnerConnectionKind, infer_record_kind};
use crate::utils::now_unix_ms;

#[derive(Serialize)]
struct RunnerInstallData {
    state: RunnerState,
    loaded: runner_manager::ServiceObservation,
    runner: RunnerRecord,
    plist_path: String,
    bootstrapped: bool,
}

#[derive(Serialize)]
struct RunnerVerifyData {
    runner_client: Option<RunnerClientRun>,
    runner_result: Option<PWRunnerRunResult>,
    state: RunnerState,
    runner_id: Option<String>,
    service_name: String,
    runner_pid: Option<i64>,
    normalized_outcome: String,
}

#[derive(Serialize)]
struct RunnerValidateData {
    updated: usize,
    missing: usize,
    /// Records with at least one verification or read-back failure, and the
    /// failures themselves, naming the record and the binary.
    invalid: usize,
    failures: Vec<runner_manager::ValidateFailure>,
}

#[derive(Serialize)]
struct RunnerNotFoundData {
    #[serde(skip_serializing_if = "Option::is_none")]
    requested_id: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    requested_service_name: Option<String>,
}

/// Emit a `not_found` envelope for a runner-lookup miss and return exit code 2.
///
/// `kind` should match the envelope kind the caller would have emitted on
/// success (e.g. `runner_remove`), so consumers can dispatch by kind and then
/// branch on `result.normalized_outcome`.
fn emit_runner_not_found(
    kind: &str,
    requested_id: Option<&str>,
    requested_service_name: Option<&str>,
) -> Result<i32, String> {
    let data = RunnerNotFoundData {
        requested_id: requested_id.map(str::to_string),
        requested_service_name: requested_service_name.map(str::to_string),
    };
    let result = json_contract::JsonResult::new(
        false,
        2,
        Some("not_found"),
        Some("runner not found in registry".to_string()),
    );
    json_contract::print_envelope(kind, result, &data)?;
    Ok(2)
}

fn runner_usage() -> String {
    let id = Selector::Id.spelling();
    let service = Selector::ServiceName.spelling();
    let selection = format!("{id} <runner-id> | {service} <name>");
    let mut usage = String::from("usage:\n");
    for &form in RunnerForm::ALL {
        let tail = match form {
            RunnerForm::Install => InstallOption::ALL
                .iter()
                .map(|option| {
                    if *option == InstallOption::Bundle {
                        format!(" {}", option.usage())
                    } else {
                        format!(" [{}]", option.usage())
                    }
                })
                .collect(),
            RunnerForm::Status => format!(" {selection}"),
            RunnerForm::Verify => format!(" {selection} [{}]", Timeout::Verify.usage()),
            RunnerForm::Remove => format!(" {selection} [{}]", Removal::SKIP_BOOTOUT),
            RunnerForm::List | RunnerForm::Validate | RunnerForm::Reconcile => String::new(),
        };
        usage.push_str(&format!("  policy-witness {}{tail}\n", form.invocation()));
    }
    usage
}

fn load_registry_or_default() -> Result<(PathBuf, RunnerRegistry), String> {
    let registry_path = runner_manager::runner_registry_path()?;
    let registry = runner_manager::load_registry(&registry_path)?;
    Ok((registry_path, registry))
}

/// The registry for a command that will replace it: the lock is taken before
/// the file is read, so the loaded contents are the ones the caller edits. The
/// guard must stay bound until the save.
fn load_registry_locked() -> Result<(PathBuf, std::fs::File, RunnerRegistry), String> {
    let registry_path = runner_manager::runner_registry_path()?;
    let lock = runner_manager::lock_registry(&registry_path)?;
    let registry = runner_manager::load_registry(&registry_path)?;
    Ok((registry_path, lock, registry))
}

/// The value after a flag, or the usage error naming the flag.
fn flag_value<'a>(args: &'a [OsString], idx: usize, flag: &str) -> Result<&'a OsString, String> {
    args.get(idx + 1)
        .ok_or_else(|| format!("missing value for {flag}"))
}

/// The kind a `runner install --kind` value names, or the refusal.
fn install_kind(raw: &str) -> Result<RunnerKind, String> {
    Reader::InstallOption
        .resolve(raw)
        .ok_or_else(|| format!("invalid value for --kind: {raw}"))
}

/// Cleanup ownership requires the plist's `XPC_SERVICE_PATH` to equal the
/// recorded bundle path, so an install given another value would write a
/// plist that `runner remove` classifies unowned and leaves in place.
fn require_bundle_service_path(
    env: &BTreeMap<String, String>,
    bundle_path: &Path,
) -> Result<(), String> {
    match env.get("XPC_SERVICE_PATH") {
        Some(value) if *value != bundle_path.display().to_string() => Err(format!(
            "--env XPC_SERVICE_PATH={value} differs from the bundle path {}; \
             omit it or supply the bundle path",
            bundle_path.display()
        )),
        _ => Ok(()),
    }
}

struct InstallArguments {
    bundle_path: PathBuf,
    service_name: Option<String>,
    scope: RunnerScope,
    identity: Option<String>,
    entitlements_path: Option<PathBuf>,
    kind_override: Option<RunnerKind>,
    allow_adhoc: bool,
    skip_bootstrap: bool,
    env: BTreeMap<String, String>,
}

fn parse_install_arguments(args: &[OsString]) -> Result<InstallArguments, String> {
    let mut bundle_path: Option<PathBuf> = None;
    let mut service_name: Option<String> = None;
    let mut scope = RunnerScope::User;
    let mut identity: Option<String> = None;
    let mut entitlements_path: Option<PathBuf> = None;
    let mut kind_override: Option<RunnerKind> = None;
    let mut allow_adhoc = false;
    let mut skip_bootstrap = false;
    let mut env: BTreeMap<String, String> = BTreeMap::new();

    let mut idx = 0;
    while idx < args.len() {
        let arg = args[idx].to_string_lossy();
        let option = InstallOption::recognize(&args[idx])
            .ok_or_else(|| format!("unknown argument: {arg}"))?;
        let value = || flag_value(args, idx, option.spelling());
        match option {
            InstallOption::Bundle => {
                let path = value()?;
                bundle_path = Some(PathBuf::from(path));
                idx += 2;
            }
            InstallOption::ServiceName => {
                let name = value()?;
                service_name = Some(name.to_string_lossy().to_string());
                idx += 2;
            }
            InstallOption::Scope => {
                let value = value()?;
                let scope_str = value.to_string_lossy();
                scope = RunnerScope::parse(scope_str.as_ref())
                    .ok_or_else(|| "invalid value for --scope".to_string())?;
                idx += 2;
            }
            InstallOption::Identity => {
                let value = value()?;
                identity = Some(value.to_string_lossy().to_string());
                idx += 2;
            }
            InstallOption::Entitlements => {
                let path = value()?;
                entitlements_path = Some(PathBuf::from(path));
                idx += 2;
            }
            InstallOption::Kind => {
                let value = value()?;
                let kind = install_kind(value.to_string_lossy().as_ref())?;
                if matches!(kind, RunnerKind::Standard) {
                    return Err(format!(
                        "runner install does not accept kind={}",
                        kind.as_str()
                    ));
                }
                kind_override = Some(kind);
                idx += 2;
            }
            InstallOption::AllowAdhoc => {
                allow_adhoc = true;
                idx += 1;
            }
            InstallOption::Env => {
                let value = value()?;
                let raw = value.to_string_lossy();
                let (key, val) = raw
                    .split_once(InstallOption::ENV_SEPARATOR)
                    .ok_or_else(|| "invalid --env (expected KEY=VALUE)".to_string())?;
                if key.is_empty() {
                    return Err("invalid --env (empty key)".to_string());
                }
                env.insert(key.to_string(), val.to_string());
                idx += 2;
            }
            InstallOption::SkipBootstrap => {
                skip_bootstrap = true;
                idx += 1;
            }
        }
    }

    let bundle_path = bundle_path.ok_or_else(|| "missing --bundle".to_string())?;
    Ok(InstallArguments {
        bundle_path,
        service_name,
        scope,
        identity,
        entitlements_path,
        kind_override,
        allow_adhoc,
        skip_bootstrap,
        env,
    })
}

fn cmd_runner_install(args: &[OsString]) -> Result<i32, String> {
    let InstallArguments {
        bundle_path,
        service_name,
        scope,
        identity,
        entitlements_path,
        kind_override,
        allow_adhoc,
        skip_bootstrap,
        mut env,
    } = parse_install_arguments(args)?;
    let bundle_path = std::fs::canonicalize(&bundle_path)
        .map_err(|e| format!("bundle path not found: {}: {e}", bundle_path.display()))?;
    if !bundle_path.exists() {
        return Err(format!("bundle path not found: {}", bundle_path.display()));
    }
    // Refused here, before the bundle is read further, the registry lock is
    // taken or anything is signed.
    require_bundle_service_path(&env, &bundle_path)?;

    // byoxpc is the only kind `runner install` accepts. The CLI parser above
    // already rejects standard; here we accept an explicit
    // `--kind byoxpc` and otherwise default to it, and reject anything that
    // somehow surfaced as a different variant (defensive).
    let kind = kind_override.unwrap_or(RunnerKind::Byoxpc);
    if !matches!(kind, RunnerKind::Byoxpc) {
        return Err(format!(
            "runner install does not accept kind={}",
            kind.as_str()
        ));
    }

    if !bundle_path.is_dir() {
        return Err(
            "external runners require a `.xpc` bundle directory (not a plain binary); \
             pass --bundle <path-to-PWRunner.xpc>"
                .to_string(),
        );
    }
    let bundle_info = read_bundle_info(&bundle_path).map_err(|e| {
        format!(
            "failed to read {}/Contents/Info.plist: {e}",
            bundle_path.display()
        )
    })?;
    runner_manager::require_current_contract(&bundle_info.contract)?;
    if bundle_info.package_type.as_deref() != Some("XPC!") {
        return Err(format!(
            "external runners require CFBundlePackageType=XPC! in Info.plist (got {:?})",
            bundle_info.package_type.as_deref().unwrap_or("absent")
        ));
    }

    let bundle_id = bundle_info.bundle_id.clone();
    let executable_path = bundle_path
        .join("Contents")
        .join("MacOS")
        .join(&bundle_info.executable);
    if !executable_path.exists() {
        return Err(format!(
            "executable path not found: {}",
            executable_path.display()
        ));
    }

    // The XPC bundle is the launchctl target and the enclosing seal. The
    // embedded worker and validator are signed first, as nested code, so the
    // seal records their hashes and the worker holds the supplied
    // entitlements; see `sign_install_tree`.
    let sign_target = bundle_path.clone();

    // Resolve the service name early so we can fail fast on registry conflicts
    // before touching codesign, launchd, or the on-disk plist. byoxpc's
    // service name must equal the bundle's CFBundleIdentifier — that's how
    // launchd routes Mach service lookups to the XPC service host.
    let runner_id = runner_manager::random_id()?;
    if let Some(requested) = service_name.as_ref() {
        if requested != &bundle_id {
            return Err(format!(
                "byoxpc service name must match CFBundleIdentifier ({bundle_id})"
            ));
        }
    }
    let service_name = bundle_id.clone();
    let bundle_id = Some(bundle_id);

    let (registry_path, _registry_lock, mut registry) = load_registry_locked()?;
    if let Some(existing) = runner_manager::conflicting_record(
        &registry,
        &service_name,
        &bundle_path.to_string_lossy(),
        &executable_path.to_string_lossy(),
    ) {
        return Err(format!(
            "service name '{}' is already registered as runner '{}'; run \
             `policy-witness {}` to remove it first",
            existing.service_name,
            existing.id,
            RunnerForm::Remove.with_selector(Selector::ServiceName, &existing.service_name)
        ));
    }

    // Authenticate the complete source inventory before any nested signature
    // or service seal is changed. Missing roles cannot be substituted.
    let source_worker_equipment_inventory =
        runner_manager::verify_equipment_inventory(&bundle_path)?;

    let plist_path = runner_manager::launchd_plist_path(&service_name, scope)?;
    match std::fs::symlink_metadata(&plist_path) {
        Ok(_) => {
            return Err(format!(
                "launchd plist already exists: {}; inspect {}",
                plist_path.display(),
                RunnerForm::Reconcile.invocation()
            ));
        }
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => (),
        Err(e) => return Err(format!("cannot inspect launchd plist: {e}")),
    }
    // Re-sign the bundle tree when the caller supplied a signing flag. The
    // two modes are:
    //   --identity <id>      : sign with the named identity, optionally
    //                          embedding --entitlements.
    //   --allow-adhoc + --entitlements : ad-hoc re-sign so the embedded
    //                                    entitlements actually match the
    //                                    plist (registry would otherwise lie).
    // Either way the embedded worker receives the entitlements and the
    // validator the identity alone, before the enclosing bundle is sealed.
    // Passing --entitlements without either flag silently used to leave the
    // existing signature untouched; that footgun is now rejected.
    if let Some(identity) = identity.as_ref() {
        runner_manager::sign_install_tree(
            &sign_target,
            identity,
            entitlements_path.as_deref(),
            &mut runner_manager::codesign_sign,
        )?;
    } else if allow_adhoc && entitlements_path.is_some() {
        runner_manager::sign_install_tree(
            &sign_target,
            "-",
            entitlements_path.as_deref(),
            &mut runner_manager::codesign_sign,
        )?;
    } else if entitlements_path.is_some() {
        return Err(
            "--entitlements requires --identity <id> or --allow-adhoc to re-sign the binary; \
             without one of those the supplied entitlements would not be embedded"
                .to_string(),
        );
    }
    runner_manager::codesign_verify(&sign_target)?;
    let signed_info = read_bundle_info(&bundle_path)?;
    runner_manager::require_current_contract(&signed_info.contract)?;
    if signed_info.contract != bundle_info.contract
        || signed_info.bundle_id != bundle_info.bundle_id
        || signed_info.executable != bundle_info.executable
        || signed_info.package_type != bundle_info.package_type
    {
        return Err("runner bundle metadata changed during signing; installation refused".into());
    }
    let signature = runner_manager::codesign_metadata(&executable_path)?;
    if signature.adhoc && !allow_adhoc {
        return Err("runner is ad-hoc signed; pass --allow-adhoc to accept".to_string());
    }

    // Always read entitlements from the binaries so the registry reflects what
    // the kernel will actually enforce, not what the caller's plist asked for.
    // The host, the worker and the validator are read back separately: the
    // worker is the process the specimen policy applies to.
    let entitlements = runner_manager::entitlements_from_codesign(&executable_path);
    let (worker_signature, worker_entitlements) =
        runner_manager::read_back(&bundle_path.join(BUNDLE_WORKER_REL))?;
    let (validator_signature, validator_entitlements) =
        runner_manager::read_back(&bundle_path.join(BUNDLE_VALIDATOR_REL))?;
    let (unentitled_worker_signature, unentitled_worker_entitlements) =
        runner_manager::read_back(&bundle_path.join(BUNDLE_UNENTITLED_WORKER_REL))?;
    let worker_equipment_inventory = runner_manager::verify_equipment_inventory(&bundle_path)?;
    let unentitled_worker_sha256 = worker_equipment_inventory
        .workers
        .iter()
        .find(|worker| worker.role == "unentitled")
        .map(|worker| worker.sha256.clone());

    let plist_path = runner_manager::launchd_plist_path(&service_name, scope)?;
    if !env.contains_key("XPC_SERVICE_PATH") {
        // libxpc expects the bundle root for the XPC service when launching directly.
        env.insert(
            "XPC_SERVICE_PATH".to_string(),
            bundle_path.display().to_string(),
        );
    }
    let plist_contents = runner_manager::build_launchd_plist(
        &service_name,
        &executable_path,
        if env.is_empty() { None } else { Some(&env) },
        kind,
    );
    let record = RunnerRecord {
        extra: Default::default(),
        state: RunnerState::Pending,
        ownership: Some(RunnerOwnership {
            extra: Default::default(),
            plist_path: plist_path.to_string_lossy().into_owned(),
            launchd_domain: runner_manager::launchctl_target(scope)?,
            owner_uid: runner_manager::current_uid_string()?
                .parse()
                .map_err(|_| "invalid uid")?,
            plist_sha256: crate::digest::sha256_hex(plist_contents.as_bytes()),
        }),
        id: runner_id.clone(),
        service_name: service_name.clone(),
        bundle_path: bundle_path.display().to_string(),
        executable_path: executable_path.display().to_string(),
        bundle_id,
        scope,
        contract: signed_info.contract,
        signature,
        entitlements,
        installed_at_unix_ms: now_unix_ms(),
        kind: Some(kind),
        worker_signature: Some(worker_signature),
        worker_entitlements: Some(worker_entitlements),
        unentitled_worker_signature: Some(unentitled_worker_signature),
        unentitled_worker_entitlements: Some(unentitled_worker_entitlements),
        unentitled_worker_sha256,
        worker_equipment_inventory: Some(
            serde_json::to_value(worker_equipment_inventory).map_err(|e| e.to_string())?,
        ),
        source_worker_equipment_inventory: Some(
            serde_json::to_value(source_worker_equipment_inventory).map_err(|e| e.to_string())?,
        ),
        validator_signature: Some(validator_signature),
        validator_entitlements: Some(validator_entitlements),
        issuer_signature: None,
        issuer_entitlements: None,
    };

    let record = runner_manager::install_record(&registry_path, &mut registry, record, || {
        runner_manager::write_launchd_plist(&plist_path, &plist_contents)?;
        if !skip_bootstrap {
            runner_manager::launchctl_bootstrap(scope, &plist_path)?;
        }
        Ok(())
    })?;
    let loaded =
        runner_manager::inspect_service(&runner_manager::launchctl_target(scope)?, &service_name);

    let data = RunnerInstallData {
        state: record.state,
        loaded,
        runner: record,
        plist_path: plist_path.display().to_string(),
        bootstrapped: !skip_bootstrap,
    };
    let result = json_contract::JsonResult::new(true, 0, Some("ok"), None);
    json_contract::print_envelope("runner_install", result, &data)?;
    Ok(0)
}

fn cmd_runner_list() -> Result<i32, String> {
    let (_, registry) = load_registry_or_default()?;
    let result = json_contract::JsonResult::new(true, 0, Some("ok"), None);
    json_contract::print_envelope("runner_registry", result, &registry)?;
    Ok(0)
}

#[derive(Default)]
struct RecordSelector(Option<(Selector, String)>);

impl RecordSelector {
    fn consume(&mut self, args: &[OsString], idx: usize) -> Result<bool, String> {
        let Some(selector) = Selector::recognize_selector(&args[idx]) else {
            return Ok(false);
        };
        if self.0.is_some() {
            return Err(format!(
                "select exactly one record with {} or {}",
                Selector::Id.spelling(),
                Selector::ServiceName.spelling()
            ));
        }
        let value = flag_value(args, idx, selector.spelling())?;
        self.0 = Some((selector, value.to_string_lossy().into_owned()));
        Ok(true)
    }

    fn required(&self, form: RunnerForm) -> Result<(Option<&str>, Option<&str>), String> {
        match &self.0 {
            Some((Selector::Id, value)) => Ok((Some(value), None)),
            Some((Selector::ServiceName, value)) => Ok((None, Some(value))),
            None => Err(format!(
                "{} requires {} or {}",
                form.invocation(),
                Selector::Id.spelling(),
                Selector::ServiceName.spelling()
            )),
        }
    }
}

fn cmd_runner_status(args: &[OsString]) -> Result<i32, String> {
    let mut selector = RecordSelector::default();

    let mut idx = 0;
    while idx < args.len() {
        if selector.consume(args, idx)? {
            idx += 2;
            continue;
        }
        let arg = args[idx].to_string_lossy();
        return Err(format!("unknown argument: {arg}"));
    }

    let (runner_id, service_name) = selector.required(RunnerForm::Status)?;
    let (_, registry) = load_registry_or_default()?;
    let record = registry.find(runner_id, service_name);

    let record = match record {
        Some(record) => record,
        None => {
            return emit_runner_not_found("runner_status", runner_id, service_name);
        }
    };

    let result = json_contract::JsonResult::new(true, 0, Some("ok"), None);
    json_contract::print_envelope("runner_status", result, record)?;
    Ok(0)
}

/// The fixed verification specimen: an allow-all policy with no probe steps.
fn verify_request() -> Value {
    json!({
        "contract": crate::json_contract::BUILD_CONTRACT,
        "specimen_id": "runner_verify",
        "run_kind": "runner_verify",
        "policy": {
            "format": "sbpl",
            "sbpl_source": "(version 1)\n(allow default)\n"
        },
        "probe_plan": []
    })
}

/// The verification projection of a received reply: its PID and outcome are
/// read only under the current response schema. Another version, or a reply
/// that fails admission, is reported as the corresponding controller outcome
/// with a null PID, never read under other rules.
fn project_verify_typed_reply(runner_result: Option<&PWRunnerRunResult>) -> (Option<i64>, String) {
    match runner_result {
        Some(reply) => match crate::run_flow::reply_version(reply) {
            crate::run_flow::ReplyVersion::Supported => {
                (Some(reply.pid), reply.normalized_outcome.clone())
            }
            crate::run_flow::ReplyVersion::Unsupported(_) => {
                (None, "unsupported_runner_response".into())
            }
            crate::run_flow::ReplyVersion::Malformed(_) => {
                (None, "malformed_runner_response".into())
            }
        },
        None => (None, "runner_response_unavailable".into()),
    }
}

fn cmd_runner_verify(args: &[OsString]) -> Result<i32, String> {
    let mut selector = RecordSelector::default();
    let mut timeout_ms: u64 = Timeout::Verify.default_ms();

    let mut idx = 0;
    while idx < args.len() {
        if selector.consume(args, idx)? {
            idx += 2;
            continue;
        }
        if args[idx] != Timeout::SPELLING {
            return Err(format!("unknown argument: {}", args[idx].to_string_lossy()));
        }
        timeout_ms = Timeout::Verify
            .parse(args.get(idx + 1))
            .ok_or_else(|| format!("invalid value for {}", Timeout::SPELLING))?;
        idx += 2;
    }

    let (runner_id, service_name) = selector.required(RunnerForm::Verify)?;
    let (_, registry) = load_registry_or_default()?;
    let record = registry.find(runner_id, service_name);

    let record = match record {
        Some(record) => record,
        None => {
            return emit_runner_not_found("runner_verify", runner_id, service_name);
        }
    };

    // The held verification request, delivered on the client's stdin like a
    // run's request; no temporary file is written.
    let held = serde_json::to_string_pretty(&verify_request())
        .map_err(|e| format!("failed to encode verify request: {e}"))?;

    let record_kind = infer_record_kind(record);
    let connection = match record_kind {
        RunnerKind::Byoxpc => RunnerConnectionKind::MachService {
            privileged: matches!(record.scope, RunnerScope::System),
        },
        RunnerKind::Standard => {
            return Err("external runners cannot be built-in kinds".to_string());
        }
    };
    runner_manager::require_current_contract(&record.contract)?;
    let (client, runner_result) =
        run_pw_runner_client(&record.service_name, &held, timeout_ms, &connection, None)?;
    let (runner_pid, outcome, exit_code, error) =
        match crate::run_flow::admit_reply(&client, runner_result.as_ref()) {
            crate::run_flow::ReplyAdmission::DeliveryFailed(error) => {
                (None, "tool_error".into(), 2, Some(error))
            }
            crate::run_flow::ReplyAdmission::Refused { refusal, error } => {
                (None, refusal.spelling().into(), 1, Some(error))
            }
            crate::run_flow::ReplyAdmission::Admitted => {
                let (pid, outcome) = project_verify_typed_reply(runner_result.as_ref());
                let code = if outcome == crate::interface::result::Label::Finished.spelling() {
                    0
                } else {
                    1
                };
                (pid, outcome, code, None)
            }
        };
    let data = RunnerVerifyData {
        runner_client: Some(client),
        runner_result,
        state: record.state,
        runner_id: Some(record.id.clone()),
        service_name: record.service_name.clone(),
        runner_pid,
        normalized_outcome: outcome.clone(),
    };
    let result =
        json_contract::JsonResult::new(exit_code == 0, exit_code, Some(outcome.as_str()), error);
    json_contract::print_envelope("runner_verify", result, &data)?;
    Ok(exit_code)
}

fn cmd_runner_remove(args: &[OsString]) -> Result<i32, String> {
    let mut selector = RecordSelector::default();
    let mut skip_bootout = false;

    let mut idx = 0;
    while idx < args.len() {
        if selector.consume(args, idx)? {
            idx += 2;
            continue;
        }
        let arg = args[idx].to_string_lossy();
        match arg.as_ref() {
            Removal::SKIP_BOOTOUT => {
                skip_bootout = true;
                idx += 1;
            }
            _ => return Err(format!("unknown argument: {arg}")),
        }
    }

    let (runner_id, service_name) = selector.required(RunnerForm::Remove)?;
    let (registry_path, _registry_lock, mut registry) = load_registry_locked()?;
    let Some(data) = runner_manager::remove_record(
        &registry_path,
        &mut registry,
        runner_id,
        service_name,
        skip_bootout,
        &mut runner_manager::NativeCleanup,
    )?
    else {
        return emit_runner_not_found("runner_remove", runner_id, service_name);
    };
    let result = json_contract::JsonResult::new(true, 0, Some("ok"), None);
    json_contract::print_envelope("runner_remove", result, &data)?;
    Ok(0)
}

/// Walk the registry, verify each runner's bundle recursively and re-read
/// the host's, the worker's and the validator's on-disk signatures and
/// entitlements, reporting which failed. This is *registry-internal*
/// validation — it does not reconcile against launchctl or LaunchAgents/.
/// Callers wanting that use the report-only reconcile command.
fn cmd_runner_validate() -> Result<i32, String> {
    let (registry_path, _registry_lock, mut registry) = load_registry_locked()?;
    let mut missing = 0usize;
    let mut invalid = 0usize;
    let mut failures = Vec::new();
    for record in registry.runners.iter_mut() {
        let exec_path = Path::new(&record.executable_path);
        if !exec_path.exists() {
            missing += 1;
            record.signature.valid = false;
            record.entitlements.error = Some("executable missing".to_string());
            continue;
        }
        let mut found = runner_manager::validate_record(
            record,
            &runner_manager::codesign_verify,
            &runner_manager::codesign_verify_binary,
            &runner_manager::read_back,
        );
        match runner_manager::verify_equipment_inventory(Path::new(&record.bundle_path)) {
            Ok(inventory) => {
                record.worker_equipment_inventory =
                    Some(serde_json::to_value(inventory).map_err(|e| e.to_string())?)
            }
            Err(error) => found.push(runner_manager::ValidateFailure {
                runner_id: record.id.clone(),
                service_name: record.service_name.clone(),
                binary: "equipment_inventory".into(),
                error,
            }),
        }
        if !found.is_empty() {
            invalid += 1;
            failures.extend(found);
        }
        if record.kind.is_none() {
            record.kind = Some(infer_record_kind(record));
        }
    }
    let updated = registry.runners.len();
    runner_manager::save_registry(&registry_path, &registry)?;

    let data = RunnerValidateData {
        updated,
        missing,
        invalid,
        failures,
    };
    let result = json_contract::JsonResult::new(true, 0, Some("ok"), None);
    json_contract::print_envelope("runner_validate", result, &data)?;
    Ok(0)
}

fn cmd_runner_reconcile() -> Result<i32, String> {
    let (path, registry) = load_registry_or_default()?;
    let mut records = Vec::new();
    let mut candidates = Vec::new();
    let mut inspection_errors = Vec::new();
    for (state, record) in registry
        .runners
        .iter()
        .map(|r| {
            (
                match r.state {
                    RunnerState::Pending => "pending",
                    RunnerState::Installed => "installed",
                },
                r,
            )
        })
        .chain(
            registry
                .pending_cleanup
                .iter()
                .map(|r| ("pending_cleanup", &r.runner)),
        )
    {
        let observation = match runner_manager::record_location(record) {
            Ok((plist_path, domain)) => {
                let service = runner_manager::inspect_service(&domain, &record.service_name);
                let plist = runner_manager::inspect_plist(&plist_path);
                json!({"recorded_state":state, "runner":record, "plist_path":plist_path, "launchd_domain":domain,
                    "service_ownership":runner_manager::service_ownership(record, &service),
                    "plist_ownership":runner_manager::plist_ownership(record, &plist),
                    "service":service, "plist":plist})
            }
            Err(error) => {
                json!({"recorded_state":state, "runner":record, "service":{"presence":"unknown"},
                "plist":{"presence":"unknown"}, "ownership":"unknown", "error":error})
            }
        };
        records.push(observation);
    }
    let mut directories = vec![(RunnerScope::System, PathBuf::from("/Library/LaunchDaemons"))];
    match runner_manager::launchd_plist_path("placeholder", RunnerScope::User) {
        Ok(path) => directories.push((
            RunnerScope::User,
            path.parent().expect("plist parent").to_path_buf(),
        )),
        Err(error) => inspection_errors.push(json!({"presence":"unknown", "error":error})),
    }
    for (scope, directory) in directories {
        let entries = match std::fs::read_dir(&directory) {
            Ok(entries) => entries,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => continue,
            Err(error) => {
                inspection_errors.push(
                    json!({"path":directory, "presence":"unknown", "error":error.to_string()}),
                );
                continue;
            }
        };
        for entry in entries {
            let entry = match entry {
                Ok(entry) => entry,
                Err(error) => {
                    inspection_errors.push(
                        json!({"path":directory, "presence":"unknown", "error":error.to_string()}),
                    );
                    continue;
                }
            };
            let plist_path = entry.path();
            if plist_path.extension().and_then(|v| v.to_str()) != Some("plist") {
                continue;
            }
            let plist = runner_manager::inspect_plist(&plist_path);
            if let Some(error) = &plist.error {
                inspection_errors
                    .push(json!({"path":plist_path,"presence":"unknown","error":error}));
            }
            let config = plist.config.as_ref();
            let label = config.and_then(|c| c.get("Label")).and_then(|v| v.as_str());
            let executable = config
                .and_then(|c| {
                    c.pointer("/ProgramArguments/0")
                        .or_else(|| c.get("Program"))
                })
                .and_then(|v| v.as_str());
            let candidate = label.is_some_and(|l| l.starts_with("com.policywitness."))
                || executable.is_some_and(|p| {
                    Path::new(p).file_name().and_then(|n| n.to_str()) == Some("PWRunner")
                })
                || (config.is_none()
                    && plist_path
                        .file_name()
                        .is_some_and(|n| n.to_string_lossy().starts_with("com.policywitness.")));
            if !candidate {
                continue;
            }
            let registered = registry
                .runners
                .iter()
                .chain(registry.pending_cleanup.iter().map(|c| &c.runner))
                .any(|r| label == Some(r.service_name.as_str()) && r.scope == scope);
            if registered {
                continue;
            }
            let service = label.and_then(|label| {
                runner_manager::launchctl_target(scope)
                    .ok()
                    .map(|domain| runner_manager::inspect_service(&domain, label))
            });
            candidates.push(json!({"recorded_state":"unregistered", "scope":scope, "service_name":label,
                "executable_path":executable, "plist_path":plist_path, "service":service, "plist":plist,
                "ownership":if config.is_none() {"unknown"} else if label.is_none() || executable.is_none() {"ambiguous"} else {"unowned"}}));
        }
    }
    let data = json!({"registry_path":path, "records":records, "candidates":candidates, "inspection_errors":inspection_errors});
    let result = json_contract::JsonResult::new(true, 0, Some("ok"), None);
    json_contract::print_envelope("runner_reconcile", result, &data)?;
    Ok(0)
}

pub fn cmd_runner(args: &[OsString]) -> Result<i32, String> {
    let Some((sub, rest)) = args.split_first() else {
        return Err(format!("missing runner command\n\n{}", runner_usage()));
    };
    let form = RunnerForm::recognize_form(sub).ok_or_else(|| {
        format!(
            "unknown runner command: {}\n\n{}",
            sub.to_string_lossy(),
            runner_usage()
        )
    })?;
    if !form.takes_arguments() && !rest.is_empty() {
        return Err(format!("{} accepts no arguments", form.invocation()));
    }
    match form {
        RunnerForm::Install => cmd_runner_install(rest),
        RunnerForm::List => cmd_runner_list(),
        RunnerForm::Status => cmd_runner_status(rest),
        RunnerForm::Verify => cmd_runner_verify(rest),
        RunnerForm::Remove => cmd_runner_remove(rest),
        RunnerForm::Validate => cmd_runner_validate(),
        RunnerForm::Reconcile => cmd_runner_reconcile(),
    }
}

#[cfg(test)]
mod install_tests {
    use super::*;

    /// The installer accepts exactly the service path its cleanup accepts:
    /// the recorded bundle path, compared as text.
    #[test]
    fn install_accepts_only_the_bundle_path_as_the_service_path() {
        let bundle = "/private/tmp/owned/PWRunner.xpc";
        let record: RunnerRecord = serde_json::from_value(json!({
            "id": "runner-owned", "service_name": "com.policywitness.test.owned",
            "bundle_path": bundle,
            "executable_path": format!("{bundle}/Contents/MacOS/PWRunner"),
            "bundle_id": "com.policywitness.test.owned", "scope": "user",
            "signature": {"valid": true, "adhoc": true},
            "entitlements": {"keys": []}, "installed_at_unix_ms": 1, "kind": "byoxpc",
        }))
        .unwrap();
        // The plist an install would write for this record with `value`, as
        // removal later observes it.
        let ownership = |value: &str| {
            let observation = runner_manager::PlistObservation {
                presence: runner_manager::Presence::Present,
                regular: true,
                owner_uid: None,
                sha256: None,
                error: None,
                config: Some(json!({
                    "Label": record.service_name,
                    "ProgramArguments":
                        [record.executable_path, "--mach-service", record.service_name],
                    "MachServices": {&record.service_name: true},
                    "EnvironmentVariables": {"XPC_SERVICE_PATH": value},
                })),
            };
            runner_manager::plist_ownership(&record, &observation)
        };
        let supplied = |value: &str| {
            let env = BTreeMap::from([
                ("XPC_SERVICE_PATH".to_string(), value.to_string()),
                ("OTHER".to_string(), "/private/tmp/elsewhere".to_string()),
            ]);
            require_bundle_service_path(&env, Path::new(bundle))
        };

        assert_eq!(supplied(bundle), Ok(()));
        assert_eq!(ownership(bundle), runner_manager::Ownership::Owned);
        for other in [
            "/private/tmp/other/PWRunner.xpc",
            "/private/tmp/owned/PWRunner.xpc/",
            "/tmp/owned/PWRunner.xpc",
            "",
        ] {
            assert_eq!(
                supplied(other),
                Err(format!(
                    "--env XPC_SERVICE_PATH={other} differs from the bundle path {bundle}; \
                     omit it or supply the bundle path"
                )),
            );
            assert_eq!(ownership(other), runner_manager::Ownership::Unowned);
        }
        // No value supplied: the installer writes the bundle path itself.
        let unrelated = BTreeMap::from([("OTHER".to_string(), bundle.to_string())]);
        assert_eq!(
            require_bundle_service_path(&unrelated, Path::new(bundle)),
            Ok(())
        );
    }
}

#[cfg(test)]
mod verify_tests {
    use super::*;

    #[test]
    fn documented_verification_wait() {
        let manifest: Value = serde_json::from_str(include_str!("../../docs/limits.json")).unwrap();
        let owned: Vec<_> = manifest["limits"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|row| {
                row["checks"].as_array().unwrap().iter().any(|check| {
                    check["path"] == "controller/src/runner_commands.rs" && check["kind"] == "value"
                })
            })
            .collect();
        assert_eq!(
            owned.len(),
            1,
            "every declared verify value owner is exercised"
        );
        assert_eq!(owned[0]["id"], "runner_verify_wait");
        assert_eq!(
            owned[0]["value"].as_u64(),
            Some(Timeout::Verify.default_ms())
        );
        assert_eq!(owned[0]["unit"], "milliseconds");
    }

    #[test]
    fn verification_request_is_the_fixed_allow_all_specimen() {
        let request = verify_request();
        assert_eq!(request["contract"], crate::json_contract::BUILD_CONTRACT);
        assert_eq!(request["probe_plan"], json!([]));
        assert_eq!(request["run_kind"], "runner_verify");
        assert_eq!(request["specimen_id"], "runner_verify");
        assert_eq!(request["policy"]["format"], "sbpl");
        // Delivered as one held string; the client reads it from stdin.
        let held = serde_json::to_string_pretty(&request).unwrap();
        assert_eq!(serde_json::from_str::<Value>(&held).unwrap(), request);
    }

    #[test]
    fn verification_launch_failure_is_an_error() {
        // A unit-test binary has no embedded client beside it: launch fails
        // before any reply exists and the error carries the tool's name.
        let error = match run_pw_runner_client(
            "controlled.service",
            "{}",
            1,
            &RunnerConnectionKind::XpcService,
            None,
        ) {
            Ok(_) => panic!("a missing client cannot be invoked"),
            Err(error) => error,
        };
        assert!(error.contains("pw-runner-client"), "{error}");
    }

    #[test]
    fn verification_projects_only_current_replies() {
        let current = crate::json_contract::BUILD_CONTRACT;
        let mut reply: PWRunnerRunResult =
            serde_json::from_value(crate::reply_fixtures::worker("finished", None)).unwrap();
        reply.pid = 77;
        assert_eq!(
            project_verify_typed_reply(None),
            (None, "runner_response_unavailable".into())
        );
        assert_eq!(
            project_verify_typed_reply(Some(&reply)),
            (Some(77), "finished".into())
        );
        for other in ["test:previous", "test:next"] {
            reply.producer.contract = other.into();
            assert_eq!(
                project_verify_typed_reply(Some(&reply)),
                (None, "unsupported_runner_response".into())
            );
        }
    }
}
