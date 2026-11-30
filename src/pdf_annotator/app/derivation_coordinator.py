"""Asynchronous destination reservation and DERIVE_PDF adoption."""

from dataclasses import asdict, dataclass
import os
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Signal

from ..util.paths import FileIdentity, SaveTarget
from ..worker.protocol import ErrorInfo, Operation
from .derivation_selection import PageSelection
from .document_session import DocumentSession, Lifecycle
from .file_resolver import MAX_PENDING_OPENS, ResolvedFile

if TYPE_CHECKING:
    from .document_manager import DocumentManager


@dataclass(frozen=True)
class DerivationSource:
    identity: FileIdentity
    generation: int
    revision: int

    @classmethod
    def current(cls, session: DocumentSession) -> "DerivationSource":
        return cls(session.identity, session.document_generation, session.document_revision)


@dataclass(frozen=True)
class DerivationResult:
    paths: tuple[str, ...] = ()
    error: ErrorInfo | None = None
    recovery_paths: tuple[str, ...] = ()


@dataclass
class PendingDerivation:
    document_id: str
    source: DerivationSource
    selection: PageSelection
    targets: tuple[SaveTarget, ...] = ()
    approved: bool = False
    request_id: int | None = None


class DerivationCoordinator(QObject):
    confirmation_needed = Signal(str, object)
    finished = Signal(str, object)

    def __init__(self, manager: "DocumentManager") -> None:
        super().__init__(manager)
        self.manager = manager
        self.pending: PendingDerivation | None = None
        self.resolving_token: int | None = None

    def available(self, document_id: str | None) -> bool:
        session = self.manager.sessions.get(document_id)
        return (session is not None and session.lifecycle == Lifecycle.READY and session.worker is not None
                and not session.saving and not session.deriving and not session.pending_mutations
                and not self.manager.shutting_down and not session.worker.failure)

    def start(self, document_id: str, source: DerivationSource, selection: PageSelection,
              paths: tuple[str, ...]) -> ErrorInfo | None:
        manager = self.manager
        if (not self.available(document_id)
                or DerivationSource.current(manager.sessions[document_id]) != source):
            return ErrorInfo("DERIVE_STALE_SOURCE", "Il PDF è cambiato. Controlla le pagine e riprova.")
        if self.pending or self.resolving_token is not None or manager.file_resolution_count >= MAX_PENDING_OPENS:
            return ErrorInfo("DERIVE_BUSY", "Attendi il completamento del controllo dei file e riprova.")
        session = manager.sessions[document_id]
        self.pending = PendingDerivation(document_id, source, selection)
        manager._request_serial += 1
        self.resolving_token = manager._request_serial
        session.deriving = True
        session.worker.pause_review(True)
        manager._resolver.submit_targets(self.resolving_token, paths)
        manager.session_changed.emit(document_id)
        return None

    def resolved(self, result: ResolvedFile) -> bool:
        if self.resolving_token != result.request_id:
            return False
        self.resolving_token = None
        pending = self.pending
        if pending is None:
            return True
        if result.error is not None:
            self._finish(DerivationResult(error=result.error))
            return True
        paths, files = set(), set()
        session = self.manager.sessions[pending.document_id]
        for target in result.targets:
            path_key = os.path.normcase(target.canonical_path)
            file_key = target.existing.file_key if target.existing else None
            owner = self.manager.destination_owner(path_key, file_key)
            if owner is not None or path_key in paths or (file_key is not None and file_key in files):
                source = path_key == session.identity.path_key or (
                    file_key is not None and file_key == session.identity.file_key)
                message = ("La destinazione coincide con il PDF sorgente." if source else
                           "Una destinazione è già aperta, riservata o ripetuta.")
                self._finish(DerivationResult(error=ErrorInfo("DERIVE_TARGET_IN_USE", message)))
                return True
            paths.add(path_key)
            if file_key is not None:
                files.add(file_key)
        pending.targets = result.targets
        self.manager._by_path.update(dict.fromkeys(paths, pending.document_id))
        self.manager._by_file.update(dict.fromkeys(files, pending.document_id))
        self.confirmation_needed.emit(pending.document_id, pending.targets)
        return True

    def reserves(self, identity: FileIdentity) -> bool:
        pending = self.pending
        if pending is None or not pending.targets:
            return False
        source = pending.source.identity
        if identity.path_key == source.path_key or (identity.file_key is not None and identity.file_key == source.file_key):
            return False
        return self.manager.destination_owner(identity.path_key, identity.file_key) == pending.document_id

    def confirm(self, document_id: str) -> None:
        if self.pending and self.pending.document_id == document_id and self.pending.targets:
            self.pending.approved = True

    def cancel(self, document_id: str) -> None:
        pending = self.pending
        if pending is None or pending.document_id != document_id:
            return
        if pending.request_id is None:
            self._finish(DerivationResult(error=ErrorInfo("DERIVE_CANCELLED", "Operazione annullata.")))
        else:
            self.manager.sessions[document_id].worker.cancel_derivation(pending.request_id)

    def poll(self, session: DocumentSession) -> None:
        pending = self.pending
        if pending is None or not pending.approved:
            return
        if pending.source != DerivationSource.current(session):
            self._finish(DerivationResult(error=ErrorInfo(
                "DERIVE_STALE_SOURCE", "Il PDF è cambiato. Controlla le pagine e riprova.")))
            return
        if pending.request_id is None:
            try:
                pending.request_id = session.worker.submit(Operation.DERIVE_PDF, {
                    "mode": pending.selection.mode, "indices": list(pending.selection.indices),
                    "revision": pending.source.revision, "targets": [asdict(t) for t in pending.targets],
                    "overwrite": any(t.existing is not None for t in pending.targets),
                })
            except ValueError:
                self._finish(DerivationResult(error=ErrorInfo(
                    "DERIVE_LIMIT", "La selezione o l’elenco delle destinazioni è troppo grande.")))
            return
        delivery = session.worker.poll(pending.request_id)
        if delivery is None:
            return
        with delivery:
            response = delivery.response
            matching = (response.document_id == pending.document_id
                        and response.document_generation == pending.source.generation
                        and response.request_id == pending.request_id
                        and response.operation == Operation.DERIVE_PDF)
            selection = pending.selection
            counts = ([last - first + 1 for first, last in selection.ranges] if selection.mode == "split"
                      else [len(selection.indices)])
            if not matching or (response.success and (
                    response.payload.get("revision") != pending.source.revision
                    or response.payload.get("page_counts") != counts)):
                result = DerivationResult(error=ErrorInfo("DERIVE_PROTOCOL", "Risposta PDF non valida."))
            elif response.success:
                result = DerivationResult(tuple(target.canonical_path for target in pending.targets),
                                          recovery_paths=tuple(response.payload.get("cleanup_paths", [])))
            else:
                result = DerivationResult(error=response.error,
                                          recovery_paths=tuple(response.payload.get("recovery_paths", [])))
        self._finish(result)

    def fail(self, session: DocumentSession, error: ErrorInfo) -> None:
        if self.pending and self.pending.document_id == session.document_id:
            self._finish(DerivationResult(error=error))

    def _finish(self, result: DerivationResult) -> None:
        pending, self.pending = self.pending, None
        for target in pending.targets:
            self.manager._by_path.pop(os.path.normcase(target.canonical_path), None)
            if target.existing and target.existing.file_key is not None:
                self.manager._by_file.pop(target.existing.file_key, None)
        session = self.manager.sessions[pending.document_id]
        session.deriving = False
        session.worker.pause_review(False)
        self.manager.session_changed.emit(session.document_id)
        self.finished.emit(session.document_id, result)
