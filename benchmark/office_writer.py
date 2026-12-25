"""VideoCUA Writer transfer tasks. Apply one operation to a new document.

The first five IDs are for development. All fixture values are local and
fixed, including the replacement text, page header and reviewer note.
"""

CASES = {
    45796: "font_courier_new",
    45803: "justify",
    56510: "center",
    69725: "page_break",
    90426: "delete_row_3",
    45802: "size_16",
    45806: "font_blue",
    45821: "underline",
    45824: "font_calibri",
    45835: "font_arial",
    45844: "subtitle",
    45851: "indent_1_inch",
    45859: "font_red",
    45861: "spacing_1_5",
    45875: "table_3x4",
    45876: "font_times_new_roman",
    45886: "uppercase",
    45897: "shadow",
    56502: "size_9",
    56503: "highlight_yellow",
    56506: "italic",
    56507: "bold_uppercase",
    56508: "header",
    56509: "superscript",
    56512: "subscript",
    56518: "font_times_new_roman",
    56520: "page_break",
    67358: "highlight_yellow",
    67360: "page_break",
    67361: "header",
    67362: "footer",
    67364: "double_spacing",
    67366: "landscape",
    67368: "bookmark",
    67374: "replace_all",
    67375: "heading_1",
    67376: "endnote",
    69727: "superscript",
    69733: "double_spacing",
    69735: "landscape",
    69736: "heading_2",
    69741: "comment",
    69743: "footnote",
    69745: "indent_1_9_cm",
    69748: "replace_all",
    69749: "shadow",
    90419: "table_5x3",
    90425: "center_table_cell",
    90430: "space_below_12pt",
    90431: "first_line_indent_1_cm",
    90453: "bookmark",
    90477: "comment",
    90481: "endnote",
    90482: "title_case",
    90491: "heading_1",
}

_LINES = ("north 2 survey", "coastal observations", "north basin", "monthly totals")
_CELLS = ("Birch", "Ash", "Cedar", "Elm")
_FONTS = {
    "font_courier_new": "Courier New",
    "font_calibri": "Calibri",
    "font_arial": "Arial",
    "font_times_new_roman": "Times New Roman",
}
_STYLES = {"heading_1": "Heading 1", "heading_2": "Heading 2", "subtitle": "Subtitle"}
_SIZES = {"size_9": 9, "size_16": 16}
_COLORS = {"font_blue": 0x0000FF, "font_red": 0xFF0000}
_INDENTS = {"indent_1_inch": 2540, "indent_1_9_cm": 1900}
_SPACING = {"spacing_1_5": 150, "double_spacing": 200}
_NOTES = {"endnote": "Endnote", "footnote": "Footnote"}
_TABLES = {"table_3x4": (3, 4), "table_5x3": (5, 3)}


def _paragraph(doc, index=0):
    cursor = doc.Text.createTextCursor()
    for _ in range(index):
        cursor.gotoNextParagraph(False)
    cursor.gotoEndOfParagraph(True)
    return cursor


def _digit(doc):
    cursor = doc.Text.createTextCursor()
    cursor.goRight(6, False)
    cursor.goRight(1, True)
    return cursor


def _insert_table(doc, rows, columns, name):
    table = doc.createInstance("com.sun.star.text.TextTable")
    table.initialize(rows, columns)
    doc.Text.insertTextContent(doc.Text.End, table, False)
    table.Name = name
    return table


def setup(doc):
    doc.Text.String = "\r".join(_LINES) + "\r"
    table = _insert_table(doc, 4, 2, "Survey")
    for index, label in enumerate(_CELLS, 1):
        table.getCellByName(f"A{index}").String = label
        table.getCellByName(f"B{index}").Value = index * 11
    _cell_cursor(doc).ParaAdjust = 0  # Table headings otherwise default to centered.


def _page(doc):
    return doc.StyleFamilies.getByName("PageStyles").getByName("Standard")


def _cell_cursor(doc):
    cell = doc.TextTables.getByName("Survey").getCellByName("A1")
    cursor = cell.createTextCursor()
    cursor.gotoEnd(True)
    return cursor


def apply(doc, action):
    """Only a fixed, local Writer operation may be selected."""
    import uno

    text = _paragraph(doc)
    if action in _FONTS:
        text.CharFontName = _FONTS[action]
    elif action in _STYLES:
        _paragraph(doc, 1).ParaStyleName = _STYLES[action]
    elif action in _SIZES:
        text.CharHeight = float(_SIZES[action])
    elif action in _COLORS:
        text.CharColor = _COLORS[action]
    elif action in _INDENTS:
        text.ParaLeftMargin = _INDENTS[action]
    elif action in _SPACING:
        spacing = uno.createUnoStruct("com.sun.star.style.LineSpacing")
        spacing.Mode = 0  # proportional
        spacing.Height = _SPACING[action]
        text.ParaLineSpacing = spacing
    elif action in _TABLES:
        _insert_table(doc, *_TABLES[action], "Results")
    elif action == "delete_row_3":
        doc.TextTables.getByName("Survey").Rows.removeByIndex(2, 1)
    elif action == "center_table_cell":
        _cell_cursor(doc).ParaAdjust = 3
    elif action in ("justify", "center"):
        text.ParaAdjust = 2 if action == "justify" else 3
    elif action == "space_below_12pt":
        text.ParaBottomMargin = 423
    elif action == "first_line_indent_1_cm":
        text.ParaFirstLineIndent = 1000
    elif action == "highlight_yellow":
        text.CharBackColor = 0xFFFF00
    elif action == "shadow":
        text.CharShadowed = True
    elif action == "underline":
        text.CharUnderline = 1
    elif action == "italic":
        text.CharPosture = uno.Enum("com.sun.star.awt.FontSlant", "ITALIC")
    elif action in ("subscript", "superscript"):
        _digit(doc).CharEscapement = 33 if action == "superscript" else -33
    elif action in ("uppercase", "bold_uppercase", "title_case"):
        text.String = text.String.title() if action == "title_case" else text.String.upper()
        if action == "bold_uppercase":
            _paragraph(doc).CharWeight = 150.0
    elif action == "replace_all":
        replace = doc.createReplaceDescriptor()
        replace.SearchString = "north"
        replace.ReplaceString = "south"
        doc.replaceAll(replace)
    elif action == "page_break":
        _paragraph(doc, 1).BreakType = uno.Enum("com.sun.star.style.BreakType", "PAGE_BEFORE")
    elif action == "header":
        _page(doc).HeaderIsOn = True
    elif action == "footer":
        _page(doc).FooterIsOn = True
    elif action == "landscape":
        page = _page(doc)
        width, height = page.Width, page.Height
        page.IsLandscape = True
        page.Width, page.Height = height, width
    elif action == "bookmark":
        marker = doc.createInstance("com.sun.star.text.Bookmark")
        marker.Name = "Start"
        doc.Text.insertTextContent(doc.Text.Start, marker, False)
    elif action in _NOTES:
        note = doc.createInstance("com.sun.star.text." + _NOTES[action])
        doc.Text.insertTextContent(text.End, note, False)
        note.String = "Source data"
    elif action == "comment":
        note = doc.createInstance("com.sun.star.text.textfield.Annotation")
        note.Content = "Review this"
        doc.Text.insertTextContent(text.End, note, False)
    else:
        raise ValueError("Unknown Writer operation")


def check(doc, action):
    """Read the mutated document through the UNO model, independently of dispatch."""
    if action in _TABLES:
        if doc.TextTables.Count != 2 or not doc.TextTables.hasByName("Results"):
            return False
        table = doc.TextTables.getByName("Results")
        return (table.Rows.Count, table.Columns.Count) == _TABLES[action]
    if action == "delete_row_3":
        table = doc.TextTables.getByName("Survey")
        return table.getDataArray() == (("Birch", 11.0), ("Ash", 22.0), ("Elm", 44.0))
    if action == "center_table_cell":
        return _cell_cursor(doc).ParaAdjust == 3
    if action in _STYLES:
        return _paragraph(doc, 1).ParaStyleName == _STYLES[action]
    if action == "page_break":
        return _paragraph(doc, 1).BreakType.value == "PAGE_BEFORE"
    if action == "header":
        return _page(doc).HeaderIsOn
    if action == "footer":
        return _page(doc).FooterIsOn
    if action == "landscape":
        page = _page(doc)
        return page.IsLandscape and page.Width > page.Height
    if action == "bookmark":
        return doc.Bookmarks.hasByName("Start") and doc.Text.compareRegionStarts(
            doc.Bookmarks.getByName("Start").Anchor, doc.Text.Start) == 0
    if action in _NOTES:
        notes = doc.Endnotes if action == "endnote" else doc.Footnotes
        return notes.Count == 1 and notes.getByIndex(0).String == "Source data"
    if action == "comment":
        fields = doc.TextFields.createEnumeration()
        while fields.hasMoreElements():
            field = fields.nextElement()
            if field.supportsService("com.sun.star.text.TextField.Annotation"):
                return field.Content == "Review this"
        return False
    text = _paragraph(doc)
    if action in _FONTS:
        return text.CharFontName == _FONTS[action]
    if action in _SIZES:
        return text.CharHeight == _SIZES[action]
    if action in _COLORS:
        return text.CharColor == _COLORS[action]
    if action in _INDENTS:
        return abs(text.ParaLeftMargin - _INDENTS[action]) <= 1
    if action in _SPACING:
        spacing = text.ParaLineSpacing
        return spacing.Mode == 0 and spacing.Height == _SPACING[action]
    if action in ("justify", "center"):
        return text.ParaAdjust == (2 if action == "justify" else 3)
    if action == "space_below_12pt":
        return abs(text.ParaBottomMargin - 423) <= 1
    if action == "first_line_indent_1_cm":
        return abs(text.ParaFirstLineIndent - 1000) <= 1
    if action == "highlight_yellow":
        return text.CharBackColor == 0xFFFF00
    if action == "shadow":
        return text.CharShadowed
    if action == "underline":
        return text.CharUnderline == 1
    if action == "italic":
        return text.CharPosture.value == "ITALIC"
    if action in ("subscript", "superscript"):
        digit = _digit(doc)
        return digit.String == "2" and digit.CharEscapement == (
            33 if action == "superscript" else -33)
    if action in ("uppercase", "bold_uppercase"):
        return text.String == "NORTH 2 SURVEY" and (text.CharWeight >= 150) == (
            action == "bold_uppercase")
    if action == "title_case":
        return text.String == "North 2 Survey"
    if action == "replace_all":
        return text.String == "south 2 survey" and _paragraph(doc, 2).String == "south basin"
    raise ValueError("Unknown Writer operation")
