def build_counterexample_prompt(category: str, failures: list[dict]) -> str:
    """Formats failing checks into a compact, surgical repair prompt (no raw log dumps)."""
    lines = [
        f"VERIFICATION FAILED [{category}]. Fix ONLY the violations below and re-run verification:",
    ]
    for i, f in enumerate(failures[:12], start=1):
        target = f.get("target", "unspecified")
        detail = f.get("detail", "constraint breached")
        expected = f.get("expected", "")
        suffix = f" | required: {expected}" if expected else ""
        lines.append(f"{i}. [{target}] {detail}{suffix}")
    lines.append("Return minimal updated Python code to resolve these exact violations.")
    return "\n".join(lines)
