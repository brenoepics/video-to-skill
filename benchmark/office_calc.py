"""Calc transfer cases. IDs refer to human demonstrations in VideoCUA."""

CASES = {
    # Development
    45833: "sort_ascending",
    56544: "bold",
    56554: "add_comment",
    45856: "hide_columns",
    69767: "merge_and_center",
    # Evaluation
    45782: "insert_sheet",
    45789: "hide_rows",
    45799: "insert_column",
    45807: "outline_border",
    45808: "set_column_width",
    45816: "minimum",
    45826: "maximum",
    45827: "average",
    45829: "count_numbers",
    45831: "yellow_background",
    45838: "sort_descending",
    45860: "insert_row",
    45867: "sum",
    45894: "set_row_height",
    45901: "percentage_format",
    46503: "currency_format",
    46504: "freeze_top_row",
    46507: "sort_ascending",
    46508: "sort_descending",
    56543: "merge_and_center",
    56545: "bottom_border",
    56548: "center_text",
    56551: "color_sheet_tab",
    56552: "lowercase",
    56553: "uppercase",
    56556: "today",
    56557: "red_font",
    56558: "underline",
    56559: "italic",
    67385: "concatenate",
    67388: "add_comment",
    69756: "freeze_top_row",
    69757: "color_sheet_tab",
    69759: "hide_columns",
    69761: "concatenate",
    69764: "trim_spaces",
    69765: "add_comment",
    69766: "wrap_text",
    69769: "count_if",
    69770: "black_background",
    69771: "bold",
    69774: "duplicate_sheet",
    90163: "rename_sheet",
    90166: "hide_gridlines",
    90172: "set_print_area",
    90176: "today",
    90183: "left_substring",
    90184: "right_substring",
    90186: "text_length",
    90236: "zoom_75",
}

# Transfer the observed operation to a different table, with common targets.
# Names, numeric samples, note text and formulas are all local constants.
_VALUES = (17, 4, 23, 6, 4, 12)
_LABEL = "West Zone"
_NOTE = "Review forecast"
_FORMULAS = {
    "minimum": ("=MIN(A1:A6)", min(_VALUES)),
    "maximum": ("=MAX(A1:A6)", max(_VALUES)),
    "average": ("=AVERAGE(A1:A6)", sum(_VALUES) / len(_VALUES)),
    "count_numbers": ("=COUNT(A1:A6)", len(_VALUES)),
    "sum": ("=SUM(A1:A6)", sum(_VALUES)),
    "concatenate": ("=CONCATENATE(C2;C3)", _LABEL + "Orders"),
    "trim_spaces": ("=TRIM(C4)", "Next Quarter"),
    "count_if": ("=COUNTIF(A1:A6;4)", _VALUES.count(4)),
    "left_substring": ("=LEFT(C2;3)", _LABEL[:3]),
    "right_substring": ("=RIGHT(C2;3)", _LABEL[-3:]),
    "text_length": ("=LEN(C2)", len(_LABEL)),
    "today": ("=TODAY()", None),
}
_FILLS = {"yellow_background": 0xFFFF00, "black_background": 0x000000}
_FORMATS = {"percentage_format": 128, "currency_format": 8}


def setup(doc):
    """Use a fresh, empty Calc document with one sheet."""
    from com.sun.star.table.CellHoriJustify import LEFT

    sheet = doc.Sheets.getByIndex(0)
    sheet.Name = "Forecast"
    sheet.getCellRangeByName("A1:C6").setDataArray(tuple(zip(
        _VALUES, ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat"),
        ("Region", _LABEL, "Orders", "  Next   Quarter ", "Plan", "Actual"),
    )))
    sheet.Columns.getByIndex(0).Width = 3200
    sheet.Rows.getByIndex(0).Height = 700
    sheet.getCellRangeByName("C2").HoriJustify = LEFT
    doc.CurrentController.ShowGrid = True
    doc.CurrentController.ZoomValue = 100


def apply(doc, action):
    """Run exactly one allowlisted operation through Calc's native API."""
    import uno
    from com.sun.star.table.CellHoriJustify import CENTER
    from com.sun.star.awt.FontSlant import ITALIC

    sheet = doc.Sheets.getByIndex(0)
    cell = sheet.getCellRangeByName("C2")
    if action in _FORMULAS:
        sheet.getCellRangeByName("E2").Formula = _FORMULAS[action][0]
        doc.calculate()
    elif action in _FILLS:
        cell.CellBackColor = _FILLS[action]
    elif action in _FORMATS:
        target = sheet.getCellRangeByName("A1:A6")
        target.NumberFormat = doc.NumberFormats.getStandardFormat(
            _FORMATS[action], target.CharLocale)
    elif action in ("sort_ascending", "sort_descending"):
        target = sheet.getCellRangeByName("A1:A6")
        field = uno.createUnoStruct("com.sun.star.table.TableSortField")
        field.Field = 0
        field.IsAscending = action == "sort_ascending"
        properties = target.createSortDescriptor()
        for prop in properties:
            if prop.Name == "SortFields":
                prop.Value = uno.Any("[]com.sun.star.table.TableSortField", (field,))
            elif prop.Name in ("ContainsHeader", "IsSortColumns"):
                prop.Value = False
        target.sort(properties)
    elif action == "insert_sheet":
        doc.Sheets.insertNewByName("Budget", 1)
    elif action == "duplicate_sheet":
        doc.Sheets.copyByName("Forecast", "Forecast copy", 1)
    elif action == "rename_sheet":
        sheet.Name = "Regional report"
    elif action == "color_sheet_tab":
        sheet.TabColor = 0x990000
    elif action == "insert_column":
        sheet.Columns.insertByIndex(1, 1)
    elif action == "insert_row":
        sheet.Rows.insertByIndex(3, 1)
    elif action == "hide_rows":
        sheet.getCellRangeByName("A3:A4").Rows.IsVisible = False
    elif action == "hide_columns":
        sheet.getCellRangeByName("A1:B1").Columns.IsVisible = False
    elif action == "set_column_width":
        sheet.Columns.getByIndex(0).Width = 2340
    elif action == "set_row_height":
        sheet.Rows.getByIndex(0).Height = 900
    elif action == "freeze_top_row":
        doc.CurrentController.freezeAtPosition(0, 1)
    elif action == "hide_gridlines":
        doc.CurrentController.ShowGrid = False
    elif action == "zoom_75":
        doc.CurrentController.ZoomValue = 75
    elif action == "set_print_area":
        sheet.setPrintAreas((sheet.getCellRangeByName("A1:C6").RangeAddress,))
    elif action == "add_comment":
        sheet.Annotations.insertNew(cell.CellAddress, _NOTE)
    elif action == "merge_and_center":
        block = sheet.getCellRangeByName("C2:D2")
        block.merge(True)
        block.HoriJustify = CENTER
    elif action == "center_text":
        cell.HoriJustify = CENTER
    elif action in ("lowercase", "uppercase"):
        cell.String = cell.String.lower() if action == "lowercase" else cell.String.upper()
    elif action == "red_font":
        cell.CharColor = 0x990000
    elif action == "bold":
        cell.CharWeight = 150.0
    elif action == "underline":
        cell.CharUnderline = 1
    elif action == "italic":
        cell.CharPosture = ITALIC
    elif action == "wrap_text":
        cell.IsTextWrapped = True
    elif action in ("bottom_border", "outline_border"):
        line = uno.createUnoStruct("com.sun.star.table.BorderLine")
        line.OuterLineWidth = 50
        cell.BottomBorder = line
        if action == "outline_border":
            cell.LeftBorder = cell.RightBorder = cell.TopBorder = line
    else:
        raise ValueError("unknown Calc operation")


def check(doc, action):
    """Inspect the live sheet, formula results and view without modifying them."""
    from datetime import date
    from math import isclose

    sheets = doc.Sheets
    sheet = sheets.getByIndex(0)
    cell = sheet.getCellRangeByName("C2")
    if action in _FORMULAS:
        result = sheet.getCellRangeByName("E2")
        formula, expected = _FORMULAS[action]
        if result.Error or result.Formula != formula:
            return False
        if action == "today":
            zero = doc.NumberFormatSettings.NullDate
            expected = (date.today() - date(zero.Year, zero.Month, zero.Day)).days
        if isinstance(expected, str):
            return result.String == expected
        return isclose(result.Value, expected)
    if action in _FILLS:
        return cell.CellBackColor == _FILLS[action]
    if action in _FORMATS:
        key = sheet.getCellRangeByName("A1:A6").NumberFormat
        return key is not None and bool(doc.NumberFormats.getByKey(key).Type & _FORMATS[action])
    if action in ("sort_ascending", "sort_descending"):
        values = sheet.getCellRangeByName("A1:A6").getDataArray()
        return [r[0] for r in values] == sorted(_VALUES, reverse=action == "sort_descending")
    if action == "insert_sheet":
        return (sheets.Count == 2 and sheets.getByIndex(1).Name == "Budget"
                and sheets.getByIndex(1).getCellRangeByName("A1").String == "")
    if action == "duplicate_sheet":
        return (sheets.Count == 2 and sheets.getByIndex(1).Name == "Forecast copy"
                and sheets.getByIndex(1).getCellRangeByName("A1:C6").getDataArray()
                == sheet.getCellRangeByName("A1:C6").getDataArray())
    if action == "rename_sheet":
        return sheets.Count == 1 and sheet.Name == "Regional report"
    if action == "color_sheet_tab":
        return sheet.TabColor == 0x990000
    if action == "insert_column":
        return sheet.getCellRangeByName("B1:D1").getDataArray() == (("", "Mon", "Region"),)
    if action == "insert_row":
        return sheet.getCellRangeByName("A3:A5").getDataArray() == ((23,), ("",), (6,))
    if action == "hide_rows":
        return [sheet.Rows.getByIndex(i).IsVisible for i in (1, 2, 3, 4)] == [True, False, False, True]
    if action == "hide_columns":
        return [sheet.Columns.getByIndex(i).IsVisible for i in (0, 1, 2)] == [False, False, True]
    if action == "set_column_width":
        return abs(sheet.Columns.getByIndex(0).Width - 2340) <= 2
    if action == "set_row_height":
        return abs(sheet.Rows.getByIndex(0).Height - 900) <= 2
    if action == "freeze_top_row":
        view = doc.CurrentController
        # Verify visible ranges. SplitRow can include an extra row at a
        # pixel boundary, even when only the first row is frozen.
        return (view.hasFrozenPanes() and view.getCount() == 2
                and view.getByIndex(0).VisibleRange.EndRow == 0
                and view.getByIndex(1).VisibleRange.StartRow == 1)
    if action == "hide_gridlines":
        return not doc.CurrentController.ShowGrid
    if action == "zoom_75":
        return doc.CurrentController.ZoomValue == 75
    if action == "set_print_area":
        areas = sheet.getPrintAreas()
        return (len(areas) == 1 and areas[0].Sheet == 0
                and (areas[0].StartColumn, areas[0].StartRow, areas[0].EndColumn,
                     areas[0].EndRow) == (0, 0, 2, 5))
    if action == "add_comment":
        return sheet.Annotations.Count == 1 and cell.Annotation.String == _NOTE
    if action in ("merge_and_center", "center_text"):
        merged = sheet.getCellRangeByName("C2:D2").getIsMerged()
        return (merged == (action == "merge_and_center")
                and cell.HoriJustify.value == "CENTER" and cell.String == _LABEL)
    if action == "lowercase":
        return cell.String == "west zone"
    if action == "uppercase":
        return cell.String == "WEST ZONE"
    if action == "red_font":
        return cell.CharColor == 0x990000
    if action == "bold":
        return cell.CharWeight >= 150
    if action == "underline":
        return cell.CharUnderline == 1
    if action == "italic":
        return cell.CharPosture.value == "ITALIC"
    if action == "wrap_text":
        return cell.IsTextWrapped
    if action in ("bottom_border", "outline_border"):
        return cell.BottomBorder.OuterLineWidth > 0 and all(
            (line.OuterLineWidth > 0) == (action == "outline_border")
            for line in (cell.TopBorder, cell.LeftBorder, cell.RightBorder))
    raise ValueError("unknown Calc objective")
