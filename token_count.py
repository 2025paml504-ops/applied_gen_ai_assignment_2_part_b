#!/usr/bin/env python3
"""Count static prompt-template tokens from faculty-layout YAML manifests."""

from __future__ import annotations

import sys
from pathlib import Path

try:
    import yaml
except ImportError as exc:
    raise SystemExit("PyYAML is required: pip install -r requirements.txt") from exc

ACTIVE = {
    "techdocs_audit": "2.1.0",
    "runbook_triage": "1.4.0",
    "architecture_contract": "1.3.0",
    "remediation_patch": "1.2.0",
}


def load_tokenizer():
    try:
        from transformers import AutoTokenizer
        return AutoTokenizer.from_pretrained("Qwen/Qwen2.5-7B-Instruct", trust_remote_code=True)
    except Exception:
        try:
            import tiktoken
            return tiktoken.get_encoding("cl100k_base")
        except Exception:
            return None


def count(text: str, tokenizer) -> int:
    if tokenizer is None:
        return max(1, len(text) // 4)
    if hasattr(tokenizer, "encode"):
        try:
            return len(tokenizer.encode(text, add_special_tokens=False))
        except TypeError:
            return len(tokenizer.encode(text))
    return max(1, len(text) // 4)


def main() -> int:
    root = Path(__file__).parent
    tokenizer = load_tokenizer()
    rows: list[tuple[str, str, int]] = []

    for prompt_id, version in ACTIVE.items():
        path = root / "registry" / "prompts" / prompt_id / f"{version}.yaml"
        if not path.exists():
            raise SystemExit(f"Missing prompt manifest: {path}")
        manifest = yaml.safe_load(path.read_text(encoding="utf-8"))
        static_text = f"{manifest['system_prompt']}\n\n{manifest['user_template']}"
        rows.append((prompt_id, version, count(static_text, tokenizer)))

    print(f"{'Prompt ID':24} {'Version':10} {'Static Tokens':>14}")
    print("-" * 50)
    total = 0
    for prompt_id, version, tokens in rows:
        print(f"{prompt_id:24} {version:10} {tokens:14,d}")
        total += tokens
    print("-" * 50)
    print(f"{'TOTAL':24} {'':10} {total:14,d}")

    assert total >= 4_000, f"Combined static tokens {total} are below 4,000"
    for prompt_id, version, tokens in rows:
        assert tokens >= 500, f"{prompt_id}@{version} has only {tokens} static tokens"
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
