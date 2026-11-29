"""Local, opt-in archive of bounded proposal fields."""

import json
import re

from ..domain.textual_review_limits import MAX_PROPOSAL_JSON_BYTES, MAX_SESSION_PROPOSALS
from .review_store import write_json
from .textual_provider import MAX_SESSION_REPLY_BYTES


FILENAME = "textual_proposals.json"
_FIELDS = ("id", "action", "original", "replacement", "before", "after", "reason")
_CREDENTIAL = re.compile(r"(?i)\b(?:bearer\s+\S+|sk-[A-Za-z0-9_-]{8,})")


class TextualProposalArchive:
    def __init__(self, transport) -> None:
        self._credential_check = getattr(transport, "contains_credential", lambda _: False)
        self._rows: list[dict] = []
        self._seen: set[tuple[int, str]] = set()
        self._bytes = 1024
        self.omitted = 0

    def remember(self, reply, slot: int | None) -> tuple[int, int]:
        start = len(self._rows)
        self._seen.add((reply.batch, reply.sha256))
        for index, item in enumerate(reply.proposals):
            if len(self._rows) >= MAX_SESSION_PROPOSALS or self._bytes >= MAX_SESSION_REPLY_BYTES:
                self.omitted += len(reply.proposals)-index
                break
            proposal = item.get("proposal") if isinstance(item, dict) else None
            label = item.get("proposal_id") if isinstance(item, dict) else None
            fields = {}
            invalid = []
            redacted = []
            if isinstance(proposal, dict):
                for key in _FIELDS:
                    if key not in proposal:
                        continue
                    value = proposal[key]
                    if not isinstance(value, str) or len(value) > MAX_PROPOSAL_JSON_BYTES:
                        invalid.append(key)
                        continue
                    try:
                        value.encode("utf-8")
                    except UnicodeError:
                        invalid.append(key)
                        continue
                    if self._credential_check(value) or _CREDENTIAL.search(value):
                        redacted.append(key)
                    else:
                        fields[key] = value
            row = {
                "batch": reply.batch, "batch_sha256_utf8": reply.sha256, "batch_slot": index+1,
                "slot": slot+index if slot is not None else None,
                "proposal_id": label if isinstance(label, str) and re.fullmatch(r"[\w.:-]{1,128}", label)
                and not self._credential_check(label) and not _CREDENTIAL.search(label) else None,
                "proposal": fields if isinstance(proposal, dict) else None,
            }
            if invalid:
                row["invalid_fields"] = invalid
            if redacted:
                row["redacted_fields"] = redacted
            encoded = len(json.dumps(row, ensure_ascii=True)) + 512
            if self._bytes + encoded > MAX_SESSION_REPLY_BYTES:
                self.omitted += 1
            else:
                self._bytes += encoded
                self._rows.append(row)
        return start, len(self._rows)

    def mark_uncollected(self, indices: tuple[int, int]) -> None:
        for row in self._rows[indices[0]:indices[1]]:
            row["slot"] = None

    def write(self, job, prepared, outcomes, replies, binding) -> None:
        for reply in replies:
            if (reply.batch, reply.sha256) not in self._seen:
                self.remember(reply, None)
        by_slot = {r["slot"]: r for r in outcomes}
        for row in self._rows:
            outcome = by_slot.get(row["slot"])
            if outcome is None:
                row["status"] = "not_planned" if row["slot"] is not None else "not_collected"
            elif (outcome["batch"], outcome["proposal_id"]) == (row["batch"], row["proposal_id"]):
                row.update(status=outcome["status"], diagnostic=outcome["diagnostic"])
            else:
                row["status"] = "unverified_outcome"
        write_json(job.store.directory / FILENAME,
                   {"version": 1, "job_id": job.job_id, "snapshot_id": binding.get("snapshot_id"),
                    "extraction_sha256": prepared.get("extraction"), "omitted": self.omitted,
                    "proposals": self._rows})
