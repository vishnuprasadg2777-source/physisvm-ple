from dataclasses import dataclass


@dataclass
class ParetoBudgetController:
    max_tokens: int = 180_000
    max_repairs: int = 3
    tokens_used: int = 0
    repairs_used: int = 0
    llm_calls: int = 0

    def record(self, tokens: int, is_repair: bool = False) -> None:
        self.tokens_used += max(0, int(tokens))
        self.llm_calls += 1
        if is_repair:
            self.repairs_used += 1

    def can_continue(self) -> bool:
        return self.tokens_used < self.max_tokens and self.repairs_used < self.max_repairs

    def summary(self) -> dict:
        return {
            "tokens_used": self.tokens_used,
            "max_tokens": self.max_tokens,
            "repairs_used": self.repairs_used,
            "max_repairs": self.max_repairs,
            "llm_calls": self.llm_calls,
        }
