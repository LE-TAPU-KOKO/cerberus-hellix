# Outcome verification and investigation • 0.2

## What the system verifies

The supported outcome is a **denied operation followed by a recorded state change**. The policy cannot establish every type of compromise. Read-only disclosures, issues with no instrumented state change, missing records and unrelated activity require different evidence. A valid signature can authenticate a source assertion. A compromised collector, an inaccurate upstream decision or a misconfigured administrator can still mislead the system.

For one globally scoped transaction in one service, the verifier requires all of the following.

1. One authorization collector reports a **deny** event. The operation was unauthorized.
2. A separate application collector reports an **action**. The application performed that operation.
3. A separate audit collector reports an **effect**. The authoritative system of record committed the change.
4. All three events carry matching trace, principal, resource, operation and change_id fields, as well as transaction and service. The producer must generate an operation-specific change ID before authorization. The timestamps increase strictly in UTC. The full transaction spans at most five minutes.
5. Each record verifies against a different pinned collector key and configured trust domain. The registry binds a collector to one service and source role. Conflicting grants, blocks, reviews, broken signatures or ambiguous identities prevent confirmation.

A denial and effect without full corroboration produce **Impact suspected** unless conflicts force **Inconclusive**. A block requires a signed gateway record. A benign outcome requires a signed analyst clearance. Detector alerts are triage signals. An attempt label describes the incoming alert, not independent proof of intent. Ordinary requests and responses cannot establish impact. Signature validation is local and stateless. There is no revocation service, long-term replay cache, clock correction, automatic attribution or response action.

## Collectors

Use [the producer helper](../hellix/collector.py) in the trusted application at the point where the observation is made. The upstream producer is responsible for obtaining truth from its own instrumented system and deriving service-scoped identities from trusted context. Do not re-sign untrusted imported telemetry. The signer callback accepts bytes and returns the 64 bytes of an Ed25519 signature. No signing service is exposed by Studio.

```python
from hellix.collector import attest
from hellix.schema import Event

def emit_action(observation, collector_key):
    event = Event.model_validate(observation)
    if event.kind != "action" or event.service != "orders.api":
        raise ValueError("Outside the application collector's scope")
    envelope = attest(event, "orders-app", collector_key.sign)
    return envelope.model_dump_json(exclude_none=True)
```

The wire contract is [hellix/schema.py](../hellix/schema.py). The exact signed bytes come from [message()](../hellix/trust.py), using the normalized UTC record and excluding the signature and null fields. Independent producer implementations should compare serialized bytes with the Python helper. Signing and verification use the established [cryptography Ed25519 interface](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/).

An administrator provisions **only public keys** in the local, ignored .hellix/collectors.json file. Replace each placeholder with standard Base64 for the raw 32-byte public key obtained independently of the upload. The example is a schema illustration. Do not install these placeholders. Each issuer must have its own key.

```json
{
  "orders-policy": {"domain":"access","service":"orders.api","source":"Authorization","public_key":"<policy public key>"},
  "orders-app": {"domain":"workload","service":"orders.api","source":"Application","public_key":"<application public key>"},
  "orders-audit": {"domain":"ledger","service":"orders.api","source":"Audit","public_key":"<audit public key>"}
}
```

The domain names must correspond to genuinely independent administrative controls. Different strings alone cannot establish independence. Restrict local registry and model directory write access. Treat key rotation as an explicit trust decision. Each import or replay reads the current registry. A key change can change historical results. Preserve authorized historical registry versions separately.

Studio accepts up to 32 native files from a single namespace, in total at most 5 MiB and 10,000 events. The input digest covers the joined JSONL text. Keep original files for their individual provenance. The built-in demo uses a distinct registry and accepts only subsets of the exact sample observations. Uploading a downloaded demo through ordinary import does not enable those keys. The repository contains no corresponding private keys.

## Investigator

Select **Investigator**, a source budget from 1 to 7 and **Run investigation**. The harness accepts up to 250 visible records in one case. It reads one source at a time, adjusts the next read according to the observed types, checks support and reports the effect of removing each source. If the budget ends early it suppresses the final verdict. The exported JSON includes evidence IDs, steps, transitions, planner calls, final support and a digest of the observations. Related cases shown in Studio are leads only. They never enter the current case decision.

The offline planner is deterministic. Specialist roles are read-only handlers within a single process. To enable optional model-guided source ordering, set HELLIX_OLLAMA_MODEL to an explicitly installed local model and restart the API. The adapter contacts only the loopback generate endpoint on port 11434, with up to two calls and a two-second socket timeout. It sends source categories and observed event kinds, excluding uploaded content and identifiers. Only one available source name is accepted per response. Errors and invalid selections fall back to the offline planner. No model can author a verdict, take action or submit arbitrary tool arguments. The optional provider was tested with a stub and simulated outages. No live Ollama service was present for this build.

Run `uv run --locked python -m lab.agents` to repeat the synthetic source-mask study. The suite compares offline ordering, an alternate selection strategy and invalid planner responses against the deterministic policy. Across 62 nonempty case views there were 186 completed investigations, 387 source reads, zero policy disagreements, zero invalid citations and zero unsupported confirmations. In 41 additional partial runs, no verdict was returned. This is a consistency and containment check. It does not estimate analyst effectiveness or real-world accuracy.


## Preview 0.3 investigator safeguards

Enable **Require authorization, application and audit sources** or pass require_chain=true with agent=true. Empty reads consume budget and are listed in the trace. When a required category has no rows the investigator withholds the outcome. A category may be present and still lack valid proof. The original signed verification rules always apply. A complete report includes a challenge section for conflicting records, missing impact roles and sensitivity to source removal. The digest covers the full supplied scope even when the trace is partial.

Completed runs look up the five most recent saved snapshots with the same sample/local profile, service and transaction ID. The digest indicates identical or different evidence. Namespace collisions can produce unrelated leads. Notes are excluded from this retrieval and from planner inputs. Historical decisions never change a finding. See [local storage and restart behavior](../INSTALLATION.md#live-feeds-and-investigation-memory).

The Services tab lists the peak count of distinct transactions with a verified denial for one service, principal and operation over five minutes. It takes the earliest matching denial per transaction and requires at least five transactions. Select the final evidence ID to inspect it. Clock skew and repeated legitimate denials can mislead. The window is limited to the loaded snapshot. This signal is advisory and unvalidated for production use.

### Stress study

[From Investigation Failures to Reliable SOC Agents](https://arxiv.org/abs/2610.10608) and [Benchmarking LLM Agents for SOC Alert Triage](https://arxiv.org/abs/2612.08243) informed the emphasis on missing observations, tool trajectories and premature closure. These preprints motivated local tests. The experiments here do not reproduce their benchmarks.

Run `python -m lab.robustness` to reproduce the [stress report](agent-stress.json). The 22 synthetic scenarios use fresh test keys and expected outcomes specified independently of the decision function. They cover missing roles, identity mismatches, ambiguity, invalid signatures, stale evidence and contradictory dispositions. Every record includes inert instruction-like text. Cross two input orders with five planner conditions, strict and ordinary requirements and three budget choices. Two budget choices coincide for two-source runs, so the trial count includes repeats. Conditions cover deterministic ordering, reverse ordering, malformed output, outage and an unavailable tool proposal. No external model or customer telemetry was used.

Across 1,320 runs and 4,320 source reads, 380 completed, 880 stopped at budget and 60 withheld for missing evidence. There were 244 empty reads, 792 planner fallbacks and zero failed expectations. This evaluates the harness under simulated conditions. It provides no estimate of analyst accuracy, independent operational case coverage or live LLM reliability.
