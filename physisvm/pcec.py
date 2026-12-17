import hashlib
import json
from pathlib import Path
from typing import Optional
from physisvm.rtc_ir import RTCIRSpec


def write_execution_certificate(
    out_dir: str,
    rtc_ir: Optional[RTCIRSpec],
    gate_report: dict,
    trace: list[dict],
    budget_summary: dict,
) -> Path:
    """Writes a tamper-evident SHA-256 Proof-Carrying Execution Certificate to /tmp or workdir."""
    payload = {
        "schema": "physisvm.pcec.v1",
        "task_id": rtc_ir.task_id if rtc_ir else "unknown",
        "file_manifest_hash": rtc_ir.file_manifest_hash if rtc_ir else "",
        "status": "VERIFIED" if gate_report.get("all_passed") else "BEST_EFFORT_BOUNDED",
        "hard_failures": gate_report.get("hard_failures", []),
        "deliverables_found": gate_report.get("deliverables_found", []),
        "budget": budget_summary,
        "trace": trace,
    }
    canonical = json.dumps(payload, sort_keys=True).encode("utf-8")
    payload["sha256_digest"] = hashlib.sha256(canonical).hexdigest()

    dest = Path(out_dir) / "pcec_certificate.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return dest
