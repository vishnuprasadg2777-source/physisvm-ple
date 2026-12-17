import os
from dataclasses import dataclass
from typing import Any
from physisvm.rtc_ir import RTCIRSpec
from physisvm.pareto_controller import ParetoBudgetController
from physisvm.counterexample import build_counterexample_prompt
from physisvm.pcec import write_execution_certificate


@dataclass
class HarnessConfig:
    max_repairs: int = 3
    token_budget: int = 180_000
    enable_file_indexer: bool = True
    enable_static_gate: bool = True
    enable_dees_repair: bool = True
    enable_early_stop: bool = True


def _default_index_script() -> str:
    return (
        "import os, json, hashlib\n"
        "files = []\n"
        "h = hashlib.sha256()\n"
        "for root, _, fnames in os.walk('.'):\n"
        "    for f in sorted(fnames):\n"
        "        p = os.path.join(root, f)\n"
        "        try:\n"
        "            sz = os.path.getsize(p)\n"
        "            files.append({'path': p, 'size': sz, 'ext': os.path.splitext(f)[1].lower()})\n"
        "            h.update(f'{p}:{sz}'.encode())\n"
        "        except OSError:\n"
        "            pass\n"
        "print(json.dumps({'count': len(files), 'hash': h.hexdigest(), 'files': files[:200]}))\n"
    )


async def run_physisvm_task(
    task_id: str,
    task_prompt: str,
    exec_fn: Any,
    llm_fn: Any,
    cfg: HarnessConfig | None = None,
) -> dict:
    cfg = cfg or HarnessConfig()
    budget = ParetoBudgetController(max_tokens=cfg.token_budget, max_repairs=cfg.max_repairs)
    trace: list[dict] = []
    rtc_ir: RTCIRSpec | None = None

    if cfg.enable_file_indexer:
        raw_index = await exec_fn(_default_index_script())
        rtc_ir = RTCIRSpec(
            task_id=task_id,
            file_count=raw_index.get("count", 0),
            files_indexed=[f["path"] for f in raw_index.get("files", [])],
            file_manifest_hash=raw_index.get("hash", ""),
        )
        trace.append({"stage": "index", "files": rtc_ir.file_count, "tokens": 0})

    synthesis = await llm_fn(
        system="You are PhysisVM-PLE. Write clean, deterministic Python to solve the engineering task, verify units/safety limits, and generate required deliverables.",
        user=f"Task:\n{task_prompt}\n\nIndexed RTC-IR:\n{rtc_ir.model_dump_json() if rtc_ir else 'None'}",
    )
    budget.record(synthesis.get("tokens", 0), is_repair=False)
    trace.append({"stage": "synthesis", "tokens": synthesis.get("tokens", 0)})

    gate_report = {"all_passed": False, "hard_failures": [], "deliverables_found": []}

    for attempt in range(cfg.max_repairs + 1):
        code = synthesis.get("code", "")

        if cfg.enable_static_gate and not code.strip():
            failures = [{"target": "script", "detail": "Empty solver script generated"}]
            if attempt < cfg.max_repairs and budget.can_continue():
                cx = build_counterexample_prompt("STATIC_SPEC_BREACH", failures)
                synthesis = await llm_fn(system="Repair the script.", user=cx)
                budget.record(synthesis.get("tokens", 0), is_repair=True)
                continue

        exec_res = await exec_fn(code)
        exit_code = exec_res.get("exit_code", 0)
        hard_failures = []
        if exit_code != 0:
            hard_failures.append({
                "target": "execution",
                "detail": str(exec_res.get("stderr", "Non-zero exit code"))[:500],
            })

        gate_report = {
            "all_passed": len(hard_failures) == 0,
            "hard_failures": hard_failures,
            "deliverables_found": exec_res.get("deliverables", []),
        }
        trace.append({
            "stage": "verify",
            "attempt": attempt,
            "passed": gate_report["all_passed"],
            "tokens_used": budget.tokens_used,
        })

        if gate_report["all_passed"] and cfg.enable_early_stop:
            break
        if not cfg.enable_dees_repair or attempt >= cfg.max_repairs or not budget.can_continue():
            break

        cx = build_counterexample_prompt("PHYSICAL_OR_EXEC_BREACH", hard_failures)
        synthesis = await llm_fn(system="Apply surgical fix only.", user=cx)
        budget.record(synthesis.get("tokens", 0), is_repair=True)

    out_dir = os.environ.get("TMPDIR", "/tmp")
    pcec_path = write_execution_certificate(out_dir, rtc_ir, gate_report, trace, budget.summary())

    return {
        "status": "VERIFIED" if gate_report["all_passed"] else "BEST_EFFORT_BOUNDED",
        "deliverables": gate_report["deliverables_found"],
        "pcec_path": str(pcec_path),
        "budget": budget.summary(),
        "trace": trace,
    }
