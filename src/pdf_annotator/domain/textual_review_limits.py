"""Bounds shared by the textual provider integration and the PDF owner."""

MAX_BATCH_PROPOSALS = 512
MAX_SESSION_PROPOSALS = 2048
# ASCII-escaped JSON, with room left in the IPC frame for local envelopes.
MAX_PROPOSAL_JSON_BYTES = 512 * 1024
