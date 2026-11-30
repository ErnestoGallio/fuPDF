"""Physical page numbers for the split/extract dialog."""

from dataclasses import dataclass
from itertools import groupby
from pathlib import Path
import re


@dataclass(frozen=True)
class PageSelection:
    mode: str
    page_count: int
    indices: tuple[int, ...] = ()

    @classmethod
    def parse(cls, mode: str, count: int, text: str) -> "PageSelection":
        if not text.strip():
            return cls(mode, count)
        pages = set()
        for part in text.split(","):
            match = re.fullmatch(r"([0-9]+)(?:\s*[-–]\s*([0-9]+))?", part.strip())
            if match is None or (mode == "split" and match[2] is not None):
                raise ValueError("Indica numeri di pagina separati da virgole." if mode == "split"
                                 else "Indica numeri o intervalli di pagine separati da virgole.")
            try:
                first = int(match[1])
                last = int(match[2]) if match[2] is not None else first
            except ValueError:
                raise ValueError("Numero di pagina non valido.") from None
            limit = count - (mode == "split")
            if not 1 <= first <= last <= limit:
                raise ValueError(f"Usa pagine da 1 a {limit}." if limit else "Il PDF ha una sola pagina.")
            if mode == "split" and first - 1 in pages:
                raise ValueError("Ogni punto di divisione deve comparire una volta sola.")
            pages.update(range(first - 1, last))
        return cls(mode, count, tuple(sorted(pages)))

    @property
    def ranges(self) -> tuple[tuple[int, int], ...]:
        """Zero-based inclusive ranges for each contiguous group."""
        if self.mode == "split":
            ends = (*self.indices, self.page_count - 1)
            starts = (0, *(index + 1 for index in self.indices))
            return tuple(zip(starts, ends, strict=True))
        ranges = []
        for _, group in groupby(enumerate(self.indices), key=lambda item: item[1] - item[0]):
            _, first = next(group)
            last = first
            for _, last in group:
                pass
            ranges.append((first, last))
        return tuple(ranges)

    @property
    def text(self) -> str:
        ranges = ((index, index) for index in self.indices) if self.mode == "split" else self.ranges
        return ", ".join(f"{first + 1}" if first == last else f"{first + 1}–{last + 1}"
                         for first, last in ranges)

    def paths(self, source: Path, destination: Path) -> tuple[str, ...]:
        if self.mode == "extract":
            return (str(destination),)
        width = max(3, len(str(self.page_count)))
        return tuple(str(destination / f"{source.stem}_p{first + 1:0{width}}-{last + 1:0{width}}.pdf")
                     for first, last in self.ranges)
