"""M24 instrumentation helpers; decisions and transformed text come from M24."""

from .normalization_ledger import NormalizationLedger, TextRange, text_hash


class _Writer:
    def __init__(self, ledger: NormalizationLedger, stage: str, output: str) -> None:
        self.ledger, self.stage, self.output, self.cursor = ledger, stage, output, 0

    def copy(self, unit: str, start: int, end: int, kind: str = "unchanged") -> None:
        if start < end:
            self.ledger.emit(self.stage,kind,(TextRange(unit,start,end),),
                TextRange(self.output,self.cursor,self.cursor+end-start),"copy")
            self.cursor += end-start

    def remove(self, unit: str, start: int, end: int, kind: str, *, excluded: bool = False) -> None:
        if start < end:
            self.ledger.emit(self.stage,kind,(TextRange(unit,start,end),),
                TextRange(self.output,self.cursor,self.cursor),"exclude" if excluded else "delete")

    def insert(self, text: str, kind: str, context: tuple[TextRange, ...]) -> None:
        self.ledger.emit(self.stage,kind,(),TextRange(self.output,self.cursor,self.cursor+len(text)),
                         "insert",generated=text,context=context)
        self.cursor += len(text)


class PageNormalizationTrace:
    def __init__(self, ledger: NormalizationLedger, page: int, root: str) -> None:
        self.ledger, self.page, self.root = ledger, page, root
        self.active = root

    def begin(self, text: str, breaks: tuple[tuple[int, int], ...]) -> None:
        unit = self.ledger.units[self.root]
        if (unit.root_text is not None and unit.root_text != text
                or unit.root_text is None and (unit.length != len(text) or unit.sha256_utf8 != text_hash(text))):
            raise ValueError("Normalization trace input differs from source")
        self.starts = [0]+[b for _,b in breaks]
        self.ends = [a for a,_ in breaks]+[len(text)]
        self.leading = [0]*len(self.starts)
        self.stage = f"page:{self.page}:line-join"
        self.output = f"page:{self.page}:lines"
        self.ledger.stage(self.stage,"m24.1d.line_join",inputs=(self.root,),outputs=(self.output,))
        self.writer = _Writer(self.ledger,self.stage,self.output)

    def line(self, index: int, kept: str, boundary: tuple[int, int], next_trim: int,
             separator: str, kind: str) -> None:
        start = self.starts[index]+self.leading[index]
        end = start+len(kept)
        self.writer.copy(self.root,start,end)
        self.writer.remove(self.root,end,self.ends[index],kind)
        a,b = boundary
        if separator == "keep":
            self.writer.copy(self.root,a,b,"confirmed_paragraph_lf")
        else:
            self.writer.remove(self.root,a,b,"hyphenation_break_removed" if separator == "drop" else "line_break_removed")
            if separator == "space":
                self.writer.insert(" ","line_join_space",(TextRange(self.root,end,b),))
        self.writer.remove(self.root,self.starts[index+1],self.starts[index+1]+next_trim,
                           "leading_boundary_whitespace_removed")
        self.leading[index+1] += next_trim

    def end_lines(self, tail: str, result: str) -> None:
        i = len(self.starts)-1
        self.writer.copy(self.root,self.starts[i]+self.leading[i],self.starts[i]+self.leading[i]+len(tail))
        self.writer.remove(self.root,self.starts[i]+self.leading[i]+len(tail),self.ends[i],"trailing_whitespace_removed")
        if self.writer.cursor != len(result):
            raise ValueError("Line transformation trace length differs from M24")
        self.ledger.unit(self.output,"line_joined",result,page=self.page)
        self.active = self.output

    def begin_cleanup(self) -> None:
        self.stage = f"page:{self.page}:paragraph-edges"
        self.output = f"page:{self.page}:edges"
        self.ledger.stage(self.stage,"m24.1d.paragraph_edges",inputs=(self.active,),outputs=(self.output,))
        self.writer = _Writer(self.ledger,self.stage,self.output)
        self.cleanup_offset = 0

    def cleanup_part(self, original_length: int, left_trim: int, kept: str, has_lf: bool) -> None:
        start = self.cleanup_offset
        self.writer.remove(self.active,start,start+left_trim,"paragraph_leading_whitespace_removed")
        self.writer.copy(self.active,start+left_trim,start+left_trim+len(kept))
        self.writer.remove(self.active,start+left_trim+len(kept),start+original_length,"paragraph_trailing_whitespace_removed")
        self.cleanup_offset += original_length
        if has_lf:
            self.writer.copy(self.active,self.cleanup_offset,self.cleanup_offset+1,"paragraph_lf_preserved")
            self.cleanup_offset += 1

    def end_cleanup(self, result: str) -> None:
        if self.writer.cursor != len(result):
            raise ValueError("Paragraph edge trace length differs from M24")
        self.ledger.unit(self.output,"paragraph_edges_trimmed",result,page=self.page)
        self.active = self.output

    def finish(self, before: str, result: str) -> None:
        stage,output = f"page:{self.page}:presence", f"page:{self.page}:normalized"
        self.ledger.stage(stage,"m24.1d.page_presence",inputs=(self.active,),outputs=(output,))
        writer = _Writer(self.ledger,stage,output)
        if result:
            writer.copy(self.active,0,len(before))
        else:
            writer.remove(self.active,0,len(before),"whitespace_only_page_removed")
        self.ledger.unit(output,"normalized_page",result,page=self.page)
        self.ledger.page_units[self.page] = output


class ParagraphReconstructionTrace:
    def __init__(self, ledger: NormalizationLedger, pages: tuple) -> None:
        self.ledger = ledger
        self.pages = {p.page:ledger.normalized_input(p.page,p.text) for p in pages}
        self.join, self.presence = "paragraphs:join", "paragraphs:presence"
        ledger.stage(self.join,"m24.2.paragraph_join",inputs=tuple(self.pages.values()))
        ledger.stage(self.presence,"m24.2.paragraph_selection")
        self.sink = "paragraphs:delimiters"
        ledger.unit(self.sink,"excluded_delimiters","")
        ledger.stage(self.join,"m24.2.paragraph_join",outputs=(self.sink,))
        self.omitted = "paragraphs:omitted"
        ledger.unit(self.omitted,"excluded_whitespace","")
        ledger.stage(self.presence,"m24.2.paragraph_selection",outputs=(self.omitted,))
        self.index = 0
        self.previous: TextRange | None = None
        self.pending()

    def pending(self) -> None:
        self.index += 1
        self.candidate = f"paragraph-candidate:{self.index}"
        self.writer = _Writer(self.ledger,self.join,self.candidate)
        self.ledger.stage(self.join,"m24.2.paragraph_join",outputs=(self.candidate,))
        self.previous = None

    def segment(self, page: int, start: int, end: int, synthetic: bool) -> None:
        source = TextRange(self.pages[page],start,end)
        if synthetic:
            context = (TextRange(self.previous.unit,self.previous.end,self.previous.end),
                       TextRange(source.unit,start,start))
            self.writer.insert(" ","cross_page_synthetic_space",context)
        self.writer.copy(source.unit,start,end,"paragraph_portion")
        self.previous = source

    def delimiter(self, page: int, offset: int) -> None:
        self.ledger.emit(self.join,"lf_is_structural_delimiter",(TextRange(self.pages[page],offset,offset+1),),
                         TextRange(self.sink,0,0),"exclude")

    def discretionary_hyphen(self, page: int, start: int, end: int) -> None:
        self.writer.remove(self.pages[page], start, end, "cross_page_discretionary_hyphen")

    def finish(self, text: str, paragraph_id: int | None) -> None:
        if self.writer.cursor != len(text):
            raise ValueError("Paragraph reconstruction trace length differs from M24")
        self.ledger.unit(self.candidate,"paragraph_candidate",text)
        self.ledger.stage(self.presence,"m24.2.paragraph_selection",inputs=(self.candidate,))
        if paragraph_id is None:
            _Writer(self.ledger,self.presence,self.omitted).remove(self.candidate,0,len(text),
                                                                 "omitted_whitespace_paragraph",excluded=True)
        else:
            output = f"paragraph:{paragraph_id}"
            self.ledger.stage(self.presence,"m24.2.paragraph_selection",outputs=(output,))
            _Writer(self.ledger,self.presence,output).copy(self.candidate,0,len(text),"accepted_paragraph")
            self.ledger.unit(output,"paragraph",text,paragraph_id=paragraph_id)
            self.ledger.paragraph_units[paragraph_id] = output
        self.pending()

    def close(self) -> None:
        # finish() prepares a pending candidate, but the final unused one never
        # becomes an output unit or contributes characters.
        stage = self.ledger.stages[self.join]
        from dataclasses import replace
        self.ledger.stages[self.join] = replace(stage,outputs=tuple(o for o in stage.outputs if o != self.candidate))
