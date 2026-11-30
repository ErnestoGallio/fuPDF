"""Virtual page grid and one progressive raster request for the visible list."""

from bisect import bisect_left
from dataclasses import dataclass
from math import trunc

from PySide6.QtCore import QAbstractListModel, QItemSelection, QItemSelectionModel, QModelIndex, QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QWheelEvent
from PySide6.QtWidgets import (
    QListView, QStyle, QStyledItemDelegate,
)

from ..viewer.raster_cache import RasterCache, RenderKey
from ..viewer.raster_image import adopt_rgb
from ..worker.protocol import Operation, THUMBNAIL_BYTES
from .document_session import DocumentSession, Lifecycle
from .ui_chrome import COLORS

CARD = QSize(190, 239)
IMAGE_BOX = QSize(152, 139)
WHEEL_PIXELS = 60
WHEEL_NOTCH = 120


class PageList(QAbstractListModel):
    def __init__(self, count: int, parent=None) -> None:
        super().__init__(parent)
        self.count = count
        self.labels: dict[int, str] = {}
        self.breaks: tuple[int, ...] = ()
        self.split = True

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else self.count

    def data(self, index: QModelIndex, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        page = index.row()
        label = self.labels.get(page)
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.AccessibleTextRole,
                    Qt.ItemDataRole.ToolTipRole):
            return f"Pagina {page + 1}" + (f" · Etichetta {label}" if label else "")
        if role == Qt.ItemDataRole.AccessibleDescriptionRole and self.split:
            group = bisect_left(self.breaks, page) + 1
            if page in self.breaks:
                return f"PDF {group}. Dividi dopo questa pagina."
            return f"PDF {group}."
        return None


class PageGrid(QListView):
    def __init__(self, session: DocumentSession, cache: RasterCache, parent=None) -> None:
        super().__init__(parent)
        self.pages = PageList(session.page_count, self)
        self.setModel(self.pages)
        self.setObjectName("derivationPages")
        self.setAccessibleName("Miniature delle pagine")
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setMovement(QListView.Movement.Static)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setLayoutMode(QListView.LayoutMode.Batched)
        self.setBatchSize(128)
        self.setUniformItemSizes(True)
        self.setGridSize(CARD)
        self.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.preview = PagePreviews(session, self, cache)
        self.setItemDelegate(PageCard(self))
        self.range_anchor: int | None = None
        self._range_click = False
        self._wheel_remainder = 0

    def wheelEvent(self, event: QWheelEvent) -> None:
        pixels = event.pixelDelta()
        if not pixels.isNull():
            delta = pixels.y()
            self._wheel_remainder = 0
        elif angle := event.angleDelta().y():
            # Preserve subpixel angular deltas until they amount to one
            # logical pixel. Pixel deltas from a touchpad already encode it.
            total = self._wheel_remainder + angle * WHEEL_PIXELS
            delta = trunc(total / WHEEL_NOTCH)
            self._wheel_remainder = total - delta * WHEEL_NOTCH
        else:
            if event.phase() in (Qt.ScrollPhase.ScrollBegin, Qt.ScrollPhase.ScrollEnd):
                self._wheel_remainder = 0
            event.ignore()
            return
        bar = self.verticalScrollBar()
        bar.setValue(bar.value() - delta)
        event.accept()

    def mousePressEvent(self, event) -> None:
        index = self.indexAt(event.position().toPoint())
        if not self.pages.split and index.isValid() and event.button() == Qt.MouseButton.LeftButton:
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                if self.range_anchor is None:
                    current = self.currentIndex()
                    self.range_anchor = current.row() if current.isValid() else index.row()
                first, last = sorted((self.range_anchor, index.row()))
                selected = QItemSelection(self.pages.index(first), self.pages.index(last))
                flag = QItemSelectionModel.SelectionFlag
                model = self.selectionModel()
                model.setCurrentIndex(index, flag.NoUpdate)
                model.select(selected, flag.Select if event.modifiers() & Qt.KeyboardModifier.ControlModifier
                             else flag.ClearAndSelect)
                self._range_click = True
                event.accept()
                return
            self.range_anchor = index.row()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self._range_click:
            self._range_click = False
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def visible_pages(self) -> tuple[int, ...]:
        area = self.viewport().rect()
        if not self.isVisible() or area.isEmpty():
            return ()
        xs = (*range(0, area.width(), CARD.width() // 2), area.right())
        ys = (*range(0, area.height(), CARD.height() // 2), area.bottom())
        pages = set()
        for y in ys:
            for x in xs:
                index = self.indexAt(QPoint(x, y))
                if index.isValid():
                    pages.add(index.row())
        return tuple(sorted(pages))


class PageCard(QStyledItemDelegate):
    def __init__(self, grid: PageGrid) -> None:
        super().__init__(grid)
        self.grid = grid

    def sizeHint(self, option, index) -> QSize:
        return CARD

    def paint(self, painter: QPainter, option, index: QModelIndex) -> None:
        grid = self.grid
        page = index.row()
        card = option.rect.adjusted(5, 4, -5, -4)
        selected = bool(option.state & QStyle.StateFlag.State_Selected) and not grid.pages.split
        group = bisect_left(grid.pages.breaks, page)
        trailing_break = group < len(grid.pages.breaks) and grid.pages.breaks[group] == page
        accent = QColor(COLORS.accent)
        border = accent if selected or (grid.pages.split and trailing_break) else QColor(COLORS.border)
        fill = QColor(COLORS.active if selected else COLORS.surface if grid.pages.split and group % 2
                      else COLORS.chrome)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(border)
        painter.setBrush(fill)
        painter.drawRoundedRect(card, 6, 6)
        if grid.pages.split and grid.pages.breaks:
            painter.setPen(accent if trailing_break else QColor(COLORS.secondary))
            painter.drawText(card.adjusted(9, 2, -9, 0), Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft,
                             f"PDF {group + 1}")
        top = card.top() + 21
        target = QRect(card.center().x() - IMAGE_BOX.width() // 2, top, IMAGE_BOX.width(), IMAGE_BOX.height())
        width, height = grid.preview.session.pages[page].displayed_size
        scale = min(target.width() / width, target.height() / height)
        size = QSize(max(1, round(width * scale)), max(1, round(height * scale)))
        image_rect = QRect(QPoint(0, 0), size)
        image_rect.moveCenter(target.center())
        with grid.preview.cache.borrow(grid.preview.key(page)) as raster:
            if raster is not None:
                painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                painter.drawImage(image_rect, raster.image)
            else:
                painter.fillRect(image_rect, QColor(COLORS.app))
                painter.setPen(QColor(COLORS.border))
                painter.drawRect(image_rect.adjusted(0, 0, -1, -1))
                if page in grid.preview.errors:
                    painter.setPen(QColor(COLORS.secondary))
                    painter.drawText(target, int(Qt.AlignmentFlag.AlignCenter) | int(Qt.TextFlag.TextWordWrap),
                                     "Miniatura non disponibile")
        painter.setPen(QColor(COLORS.primary))
        align = Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter
        painter.drawText(QRect(card.left(), top + 139, card.width(), 21), align, f"Pagina {page + 1}")
        label = grid.pages.labels.get(page)
        if label:
            label_text = option.fontMetrics.elidedText(f"Etichetta {label}", Qt.TextElideMode.ElideRight,
                                                       card.width() - 12)
            painter.setPen(QColor(COLORS.secondary))
            painter.drawText(QRect(card.left(), top + 159, card.width(), 16), align, label_text)
        if grid.pages.split and page < grid.pages.count - 1:
            x, y = card.left() + 8, card.bottom() - 18
            painter.setPen(accent if trailing_break else QColor(COLORS.secondary))
            painter.setBrush(accent if trailing_break else Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRect(x, y, 12, 12), 2, 2)
            if trailing_break:
                painter.setPen(QPen(QColor(COLORS.app), 1.5))
                painter.drawLine(x + 3, y + 6, x + 5, y + 8)
                painter.drawLine(x + 5, y + 8, x + 10, y + 3)
            painter.setPen(QColor(COLORS.primary))
            painter.drawText(QRect(x + 18, card.bottom() - 34, card.width() - 29, 32),
                             int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
                             | int(Qt.TextFlag.TextWordWrap),
                             "Dividi dopo questa pagina")
        if option.state & QStyle.StateFlag.State_HasFocus:
            painter.setPen(accent)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(card.adjusted(2, 2, -2, -2), 5, 5)
        painter.restore()


@dataclass(frozen=True)
class PreviewTicket:
    request: int
    page: int
    revision: int


class PagePreviews:
    def __init__(self, session: DocumentSession, grid: PageGrid, cache: RasterCache) -> None:
        self.session, self.grid, self.cache = session, grid, cache
        self.scope = f"preview:{session.document_id}"
        self.generation = session.document_generation
        self.revision = session.document_revision
        self.dpr = grid.devicePixelRatioF()
        self.pending: PreviewTicket | None = None
        self.errors: set[int] = set()
        self.adopted = 0

    def key(self, page: int) -> RenderKey:
        return RenderKey(self.scope, self.generation, page, 1.0, self.dpr)

    def cancel(self) -> None:
        if self.pending is not None:
            if self.session.worker is not None:
                self.session.worker.cancel_thumbnail(self.pending.request)
            self.pending = None

    def clear(self) -> None:
        self.cancel()
        self.cache.remove_document(self.scope)

    def poll(self) -> None:
        session = self.session
        worker = session.worker
        dpr = self.grid.devicePixelRatioF()
        if (self.generation, self.revision, self.dpr) != (
                session.document_generation, session.document_revision, dpr):
            self.clear()
            self.errors.clear()
            self.grid.pages.labels.clear()
            self.generation, self.revision, self.dpr = session.document_generation, session.document_revision, dpr
            self.grid.viewport().update()
        if (session.lifecycle != Lifecycle.READY or session.pending_mutations or session.saving
                or session.deriving or worker is None):
            self.cancel()
            return
        visible = self.grid.visible_pages()
        self.cache.set_relevance(self.scope, visible, ())
        if self.pending and self.pending.page not in visible:
            self.cancel()
        if self.pending:
            ticket = self.pending
            delivery = worker.poll(ticket.request)
            if delivery is None:
                if not worker.is_pending(ticket.request):
                    self.pending = None
                return
            self.pending = None
            with delivery:
                result = delivery.response
                p = result.payload
                if (result.document_id == session.document_id and result.document_generation == self.generation
                        and result.request_id == ticket.request and result.operation == Operation.THUMBNAIL):
                    if not result.success:
                        if result.error.code != "DERIVE_STALE_REVISION":
                            self.errors.add(ticket.page)
                    elif p["revision"] == ticket.revision and p["page_index"] == ticket.page:
                        self._adopt(ticket.page, p, delivery, visible)
            self.grid.viewport().update(self.grid.visualRect(self.grid.pages.index(ticket.page)))
        for page in visible:
            if page not in self.errors and self.cache.get(self.key(page), record=False) is None:
                request = worker.submit(Operation.THUMBNAIL, {
                    "page_index": page, "revision": self.revision,
                    "width": IMAGE_BOX.width() * self.dpr, "height": IMAGE_BOX.height() * self.dpr})
                if request is not None:
                    self.pending = PreviewTicket(request, page, self.revision)
                break

    def _adopt(self, page: int, p: dict, delivery, visible: tuple[int, ...]) -> None:
        cost = ((3 * p["width"] + 3) // 4 * 4) * p["height"]
        if cost > THUMBNAIL_BYTES:
            self.errors.add(page)
            return
        # Keep recent offscreen pages only. All images still participate in
        # the application-wide resident byte budget.
        offscreen = [key for key in self.cache.keys
                     if key.document_id == self.scope and key.page_index not in visible]
        for key in offscreen[:-24]:
            self.cache.remove(key)
        try:
            stored = self.cache.put(self.key(page), cost, p["raster_scale"], lambda: adopt_rgb(delivery))
        except (ValueError, MemoryError):
            self.errors.add(page)
            return
        if stored:
            self.adopted += 1
            label = p.get("label")
            if label and label != str(page + 1):
                self.grid.pages.labels[page] = label
                model_index = self.grid.pages.index(page)
                self.grid.pages.dataChanged.emit(model_index, model_index)
