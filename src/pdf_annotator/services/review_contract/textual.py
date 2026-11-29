"""Responses request and envelope for the M26.5 proposal contract."""

from dataclasses import dataclass
from decimal import Decimal
import json

from ...domain.textual_review_limits import MAX_BATCH_PROPOSALS, MAX_PROPOSAL_JSON_BYTES
from .corrections import unique_keys
from .metrics import Rates, estimated_cost
from .responses import RunFailure, response_text


PROPOSAL_FORMAT = {
    "type": "json_schema",
    "name": "textual_editorial_proposals",
    # Optional fields retain their M26.5 shape. The worker validates each item
    # independently, so one invalid proposal cannot drop its valid neighbors.
    "strict": False,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["proposals"],
        "properties": {"proposals": {"type": "array", "items": {
            "type": "object",
            "additionalProperties": False,
            "required": ["id", "action", "reason"],
            "properties": {
                **{key: {"type": "string"} for key in ("id", "reason", "original", "replacement", "before", "after")},
                "action": {"type": "string", "enum": ["replace", "delete", "insert", "comment"]},
            },
        }}},
    },
}


def _text_message(role: str, text: str) -> dict:
    return {"role": role, "content": [{"type": "input_text", "text": text}]}


@dataclass(frozen=True)
class TextualPrompt:
    instructions: str
    context: dict[str, str]

    def _context_message(self) -> str:
        return ("Contesto editoriale dell’opera (dati JSON)\n"
                + json.dumps(self.context, ensure_ascii=False, sort_keys=True)) if self.context else ""

    def request(self, payload: bytes, model: str, reasoning: str, max_output_tokens: int) -> bytes:
        context = self._context_message()
        messages = [_text_message("user", context)] if context else []
        messages.append(_text_message("user", payload.decode("utf-8")))
        return json.dumps({
            "instructions": self.instructions,
            "input": messages,
            "model": model,
            "reasoning": {"effort": reasoning},
            "text": {"format": PROPOSAL_FORMAT},
            "store": False,
            "service_tier": "default",
            "max_output_tokens": max_output_tokens,
        }, ensure_ascii=False).encode("utf-8")

    def overhead_bytes(self) -> int:
        return sum(len(text.encode("utf-8")) for text in (
            self.instructions, self._context_message(), json.dumps(PROPOSAL_FORMAT, separators=(",", ":"))))


def input_tokens(payload_bytes: int, overhead_bytes: int, *, conservative: bool = False) -> int:
    # No tokenizer is bundled. Use half the UTF-8 byte count for the estimate
    # and the full count for admission, with allowance for message framing.
    size = payload_bytes + overhead_bytes
    return (size if conservative else (size + 1) // 2) + 256


def planned_cost(inputs: int, outputs: int, rates: Rates, model: str) -> Decimal:
    return estimated_cost({"input_tokens": inputs, "output_tokens": outputs,
                           "cached_input_tokens": 0, "cache_write_tokens": inputs}, rates, model)


class ProposalEnvelopeError(RunFailure):
    def __init__(self, code: str, received: int = 0) -> None:
        super().__init__(code)
        self.received = received


def _invalid_constant(value: str) -> None:
    raise ValueError("Non-JSON number")


def parse_proposals(response: dict) -> list[object]:
    text = response_text(response)
    if len(text) > MAX_PROPOSAL_JSON_BYTES:
        raise ProposalEnvelopeError("proposal_size_limit")
    try:
        parsed = json.loads(text, object_pairs_hook=unique_keys, parse_constant=_invalid_constant)
    except (ValueError, RecursionError):
        raise RunFailure("invalid_proposal_json") from None
    if not isinstance(parsed, dict) or set(parsed) != {"proposals"} or not isinstance(parsed["proposals"], list):
        raise RunFailure("invalid_proposal_envelope")
    proposals = parsed["proposals"]
    if len(proposals) > MAX_BATCH_PROPOSALS:
        raise ProposalEnvelopeError("batch_proposal_limit", len(proposals))
    if len(json.dumps(proposals, ensure_ascii=True, separators=(",", ":"))) > MAX_PROPOSAL_JSON_BYTES:
        raise ProposalEnvelopeError("proposal_size_limit", len(proposals))
    return proposals
