"""Worker-only transaction for PDF split and extraction."""

from dataclasses import dataclass
import logging
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import TYPE_CHECKING, Callable

from ..util.paths import FileIdentity, SaveTarget, identify_file, identify_save_target
from .derived_structure import DerivativeValidationError, UnsupportedStructure, write_validated_derivative
from .review_snapshot import write_snapshot
from .save_service import _sync, _temporary
from .save_validation import semantic_digest

if TYPE_CHECKING:
    import pymupdf


class DeriveError(ValueError):
    def __init__(self, code: str, message: str, paths: tuple[str, ...] = ()) -> None:
        super().__init__(message)
        self.code, self.paths = code, paths


def _install(candidate: Path, target: Path) -> None:
    # Both operations publish an adjacent file atomically and fail if the
    # final name appeared after the identity check.
    if os.name == "nt":
        os.rename(candidate, target)
    else:
        os.link(candidate, target)


def _page_groups(mode: str, indices: list[int], count: int) -> tuple[tuple[int, ...], ...]:
    if not indices or any(type(i) is not int or not 0 <= i < count for i in indices):
        raise ValueError("Invalid physical page indices")
    ordered = sorted(set(indices))
    if mode == "extract":
        return (tuple(ordered),)
    if mode != "split" or ordered[-1] == count - 1 or len(ordered) != len(indices):
        raise ValueError("Invalid split points")
    # Index i ends the group at physical page i (displayed ordinal i + 1).
    boundaries = [0, *(i + 1 for i in ordered), count]
    return tuple(tuple(range(first, end)) for first, end in zip(boundaries, boundaries[1:]))


@dataclass
class _Destination:
    target: SaveTarget
    candidate: Path | None = None
    backup: Path | None = None
    parked: bool = False
    installed: FileIdentity | None = None

    @property
    def path(self) -> Path:
        return Path(self.target.canonical_path)

    def check(self) -> None:
        if identify_save_target(str(self.path)) != self.target:
            raise FileExistsError("Destination changed")

    def publish(self) -> None:
        self.check()
        if self.backup is not None:
            os.replace(self.path, self.backup)
            self.parked = True
            if FileIdentity.from_stat(str(self.path), self.backup.stat()) != self.target.existing:
                raise FileExistsError("Destination changed during publication")
        identity = FileIdentity.from_stat(str(self.path), self.candidate.stat())
        _install(self.candidate, self.path)
        self.installed = identity

    def rollback(self) -> None:
        if self.installed is not None:
            try:
                current = identify_file(str(self.path))
            except FileNotFoundError:
                current = None
            if current == self.installed:
                self.path.unlink()
                self.installed = None
            elif current is not None:
                raise FileExistsError("Published file changed")
        if self.parked:
            _install(self.backup, self.path)
            self.parked = False

    def clean(self, committed: bool) -> list[str]:
        remaining = []
        for path in (self.candidate, self.backup):
            if path is None:
                continue
            if path == self.backup and self.parked and not committed:
                remaining.append(str(path))
                continue
            try:
                path.unlink(missing_ok=True)
            except OSError:
                remaining.append(str(path))
        return remaining


def _plan(data: dict, count: int, revision: int,
          source: FileIdentity) -> tuple[tuple[tuple[int, ...], ...], list[_Destination]]:
    if (set(data) != {"mode", "indices", "targets", "revision", "overwrite"}
            or not isinstance(data["indices"], list) or not isinstance(data["targets"], list)
            or type(data["overwrite"]) is not bool or type(data["revision"]) is not int):
        raise ValueError("Invalid request")
    if data["revision"] != revision:
        raise DeriveError("DERIVE_STALE_REVISION", "La revisione del PDF sorgente è cambiata.")
    groups = _page_groups(data["mode"], data["indices"], count)
    if len(data["targets"]) != len(groups):
        raise ValueError("Wrong destination count")
    destinations = []
    paths = {source.path_key}
    file_keys = {source.file_key}
    for record in data["targets"]:
        if not isinstance(record, dict) or record.keys() != {"canonical_path", "existing"}:
            raise ValueError("Invalid destination identity")
        path = Path(record["canonical_path"])
        if not path.is_absolute():
            raise ValueError("Expected absolute destination")
        existing = FileIdentity(**record["existing"]) if record["existing"] is not None else None
        if existing is not None and not data["overwrite"]:
            raise FileExistsError("Overwrite confirmation required")
        target = SaveTarget(str(path), existing)
        destination = _Destination(target)
        destination.check()
        path_key = os.path.normcase(str(path))
        file_key = existing.file_key if existing is not None else None
        if path_key in paths or (file_key is not None and file_key in file_keys):
            raise FileExistsError("Destination aliases source or another destination")
        paths.add(path_key)
        file_keys.add(file_key)
        destinations.append(destination)
    return groups, destinations


def derive_documents(doc: "pymupdf.Document", source: FileIdentity, revision: int,
                     data: dict, is_cancelled: Callable[[], bool]) -> dict:
    started = perf_counter()
    destinations: list[_Destination] = []
    timing_ms = {}
    phase = "preflight"
    committed = False
    issue = None
    cleanup_paths: list[str] = []

    def check_source() -> None:
        if identify_file(source.canonical_path) != source:
            raise FileExistsError("Source changed")

    def cancelled() -> None:
        if is_cancelled():
            raise DeriveError("DERIVE_CANCELLED", "Operazione annullata.")

    try:
        cancelled()
        check_source()
        groups, destinations = _plan(data, doc.page_count, revision, source)
        for dest in destinations:
            cancelled()
            dest.candidate = _temporary(dest.path, "derived")
            if dest.target.existing is not None:
                dest.backup = _temporary(dest.path, "derived-original")
        timing_ms["preflight"] = (perf_counter() - started) * 1000
        phase = "snapshot"
        snapshot_started = perf_counter()
        with TemporaryDirectory(prefix="fupdf-derived-") as directory:
            snapshot = Path(directory) / "source.pdf"
            source_digest = semantic_digest(doc)
            write_snapshot(doc, snapshot)
            check_source()
            timing_ms["snapshot"] = (perf_counter() - snapshot_started) * 1000
            phase = "candidates"
            candidates_started = perf_counter()
            for i, (pages, dest) in enumerate(zip(groups, destinations, strict=True)):
                cancelled()
                write_validated_derivative(snapshot, dest.candidate, pages, source_digest,
                                           cancelled, verify_snapshot=i == 0)
                _sync(dest.candidate)
            timing_ms["candidates"] = (perf_counter() - candidates_started) * 1000
        phase = "publication"
        publication_started = perf_counter()
        check_source()
        for dest in destinations:
            dest.check()
        cancelled()
        # Cancellation is cooperative up to this barrier. Complete or roll
        # back the entire batch once final names start changing.
        for dest in destinations:
            dest.publish()
        committed = True
        timing_ms["publication"] = (perf_counter() - publication_started) * 1000
    except Exception as exc:
        logging.getLogger("pdf_annotator").warning("derive phase=%s error=%s", phase, type(exc).__name__)
        if isinstance(exc, DeriveError):
            issue = exc
        elif isinstance(exc, UnsupportedStructure):
            issue = DeriveError("DERIVE_UNSUPPORTED", str(exc))
        elif isinstance(exc, DerivativeValidationError):
            issue = DeriveError("DERIVE_FAILED", str(exc))
        elif isinstance(exc, (FileExistsError, FileNotFoundError)):
            issue = DeriveError("DERIVE_CONFLICT", "Origine o destinazione cambiata, non valida o in uso.")
        elif isinstance(exc, PermissionError):
            issue = DeriveError("DERIVE_WRITE_FAILED", "Impossibile scrivere nella destinazione. Controlla i permessi o scegli un’altra cartella.")
        elif phase == "preflight" and isinstance(exc, (ValueError, TypeError)):
            issue = DeriveError("DERIVE_INVALID_REQUEST", "Pagine o destinazioni non valide.")
        else:
            issue = DeriveError("DERIVE_FAILED", "Impossibile scrivere o validare i PDF. Controlla la destinazione e lo spazio disponibile.")
    finally:
        if not committed:
            for dest in reversed(destinations):
                try:
                    dest.rollback()
                except (OSError, ValueError):
                    cleanup_paths.append(str(dest.path))
        for dest in destinations:
            cleanup_paths.extend(dest.clean(committed))
    if issue is not None:
        if cleanup_paths:
            raise DeriveError("DERIVE_RECOVERY", "Ripristino o pulizia incompleti.", tuple(cleanup_paths)) from issue
        raise issue
    timing_ms["worker_total"] = (perf_counter() - started) * 1000
    return {"revision": revision, "page_counts": [len(group) for group in groups],
            "timing_ms": timing_ms, "cleanup_paths": cleanup_paths}
