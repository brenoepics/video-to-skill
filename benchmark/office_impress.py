"""A bounded vocabulary for transferring an Impress edit onto a new deck."""

CASES = {
    45804: "hide_slide",
    45818: "title_size_36",
    45852: "shape_shadow",
    56540: "group_objects",
    90343: "insert_five_point_star",
    45785: "reorder_slides",
    45811: "hide_slide",
    45814: "insert_line",
    45819: "slide_numbers",
    45830: "add_footer",
    45849: "wipe_transition",
    45868: "insert_blank_slide",
    45872: "insert_rectangle",
    45887: "insert_comment",
    46515: "loop_slideshow",
    56523: "gradient_background",
    56528: "purple_background",
    56531: "round_shape_corners",
    56537: "copy_text_box_to_another_slide",
    67402: "auto_advance_one_second",
    67403: "duplicate_slide",
    67407: "group_objects",
    67412: "add_speaker_notes",
    67416: "gradient_fill_shape",
    67417: "insert_table_4_by_3",
    69776: "yellow_background",
    69777: "wipe_transition",
    69778: "add_footer",
    69779: "duplicate_slide",
    69785: "group_objects",
    69790: "slide_numbers",
    69792: "title_dark_red",
    69797: "auto_advance_one_second",
    69798: "hide_slide",
    69799: "gradient_fill_shape",
    90329: "rename_slide_introduction",
    90331: "insert_blank_slide",
    90333: "green_background",
    90336: "align_objects_left",
    90337: "align_objects_right",
    90338: "align_objects_top",
    90341: "insert_yellow_rectangle",
    90342: "insert_right_arrow",
    90345: "rotate_45_clockwise",
    90349: "title_font_arial_black",
    90350: "text_size_18",
    90351: "title_blue",
    90352: "italic",
    90353: "bold",
    90354: "underline",
    90366: "shape_shadow",
    90367: "border_width_3mm",
    90368: "border_red",
    90374: "add_speaker_notes",
    90410: "insert_table_3_rows_2_columns",
}

_DRAW = "com.sun.star.drawing."
_TITLE, _BODY = "Flight plan", "Review dates"
_NOTE = "Allow ten minutes for questions."
_BLUE = 0x3078AA
_YELLOW = 0xFFFF00
_BACKGROUND = {"purple_background": 0x800080, "yellow_background": _YELLOW,
               "green_background": 0x008000}
# Each transfer targets a fixed object on the same two-slide fixture.
_EDITS = {
    "title_size_36": (0, "CharHeight", 36.0),
    "title_dark_red": (0, "CharColor", 0x990000),
    "title_blue": (0, "CharColor", 0x0000FF),
    "title_font_arial_black": (0, "CharFontName", "Arial Black"),
    "underline": (0, "CharUnderline", 1),
    "text_size_18": (1, "CharHeight", 18.0),
    "bold": (1, "CharWeight", 150.0),
    "shape_shadow": (2, "Shadow", True),
    "round_shape_corners": (2, "CornerRadius", 600),
    "rotate_45_clockwise": (2, "RotateAngle", 31500),
    "border_width_3mm": (2, "LineWidth", 300),
    "border_red": (2, "LineColor", 0xFF0000),
}
_TABLES = {"insert_table_4_by_3": (4, 3), "insert_table_3_rows_2_columns": (2, 3)}
_ALIGN = {"align_objects_left", "align_objects_right", "align_objects_top"}
_POLYGONS = {
    "insert_right_arrow": ((0, 700), (2000, 700), (2000, 0), (3400, 1200),
                           (2000, 2400), (2000, 1700), (0, 1700)),
    "insert_five_point_star": ((1500, 0), (1850, 1000), (3000, 1000), (2100, 1660),
                               (2420, 2750), (1500, 2100), (580, 2750), (900, 1660),
                               (0, 1000), (1150, 1000)),
}


def _shape(doc, page, kind, x, y, w, h):
    import uno
    shape = doc.createInstance(_DRAW + kind + "Shape")
    page.add(shape)
    shape.Position = uno.createUnoStruct("com.sun.star.awt.Point", x, y)
    shape.Size = uno.createUnoStruct("com.sun.star.awt.Size", w, h)
    return shape


def setup(doc):
    """An editable title slide, two differently sized objects and a blank slide."""
    page = doc.DrawPages[0]
    page.Name = "Schedule"
    page[0].String = _TITLE
    page[1].String = _BODY
    page.IsFooterVisible = False
    for kind, x, y, w, h in (("Rectangle", 3000, 9000, 5000, 2400),
                             ("Ellipse", 11500, 12300, 3500, 2000)):
        _shape(doc, page, kind, x, y, w, h).FillColor = _BLUE
    second = doc.DrawPages.insertNewByIndex(1)
    second.Layout = 20  # Blank layout
    second.Name = "Appendix"


def _notes(page):
    return next(shape for shape in page.NotesPage
                if shape.ShapeType == "com.sun.star.presentation.NotesShape")


def apply(doc, action):
    """Execute a fixed edit in Impress. No generated commands are dispatched."""
    import uno
    pages = doc.DrawPages
    page = pages[0]
    if action in _EDITS:
        index, attr, value = _EDITS[action]
        setattr(page[index], attr, value)
    elif action == "italic":
        page[1].CharPosture = uno.Enum("com.sun.star.awt.FontSlant", "ITALIC")
    elif action == "hide_slide":
        page.Visible = False
    elif action == "rename_slide_introduction":
        page.Name = "Introduction"
    elif action == "slide_numbers":
        for slide in pages:
            slide.IsPageNumberVisible = True
    elif action == "add_footer":
        page.FooterText = "Planning session"
        page.IsFooterVisible = True
    elif action == "add_speaker_notes":
        _notes(page).String = _NOTE
    elif action == "insert_comment":
        page.createAndInsertAnnotation().TextRange.String = "Check the dates"
    elif action == "loop_slideshow":
        doc.Presentation.IsEndless = True
    elif action == "auto_advance_one_second":
        page.Duration = 1
        page.Change = 1
    elif action == "wipe_transition":
        page.Effect = uno.Enum("com.sun.star.presentation.FadeEffect", "FADE_FROM_LEFT")
    elif action == "insert_blank_slide":
        pages.insertNewByIndex(pages.Count).Layout = 20
    elif action == "duplicate_slide":
        doc.duplicate(page)
    elif action == "reorder_slides":
        ctx = uno.getComponentContext()
        helper = ctx.ServiceManager.createInstanceWithContext(
            "com.sun.star.frame.DispatchHelper", ctx)
        doc.CurrentController.CurrentPage = pages[1]
        helper.executeDispatch(doc.CurrentController.Frame, ".uno:MovePageFirst", "", 0, ())
    elif action == "copy_text_box_to_another_slide":
        target = _shape(doc, pages[1], "Text", 2500, 3500, 11000, 2300)
        target.String = page[1].String
        target.CharHeight = page[1].CharHeight
    elif action == "group_objects":
        ctx = uno.getComponentContext()
        group = ctx.ServiceManager.createInstanceWithContext(_DRAW + "ShapeCollection", ctx)
        group.add(page[2])
        group.add(page[3])
        page.group(group)
    elif action in _ALIGN:
        first, second = page[2], page[3]
        pos = second.Position
        if action == "align_objects_top":
            pos.Y = first.Position.Y
        elif action == "align_objects_left":
            pos.X = first.Position.X
        else:
            pos.X = first.Position.X + first.Size.Width - second.Size.Width
        second.Position = pos
    elif action in _BACKGROUND or action == "gradient_background":
        bg = doc.createInstance(_DRAW + "Background")
        if action in _BACKGROUND:
            bg.FillStyle = uno.Enum(_DRAW + "FillStyle", "SOLID")
            bg.FillColor = _BACKGROUND[action]
        else:
            bg.FillStyle = uno.Enum(_DRAW + "FillStyle", "GRADIENT")
        page.Background = bg
    elif action == "gradient_fill_shape":
        page[2].FillStyle = uno.Enum(_DRAW + "FillStyle", "GRADIENT")
    elif action == "insert_line":
        _shape(doc, page, "Line", 17000, 9500, 4800, 1400)
    elif action in ("insert_rectangle", "insert_yellow_rectangle"):
        box = _shape(doc, page, "Rectangle", 17000, 9500, 4800, 2300)
        box.FillColor = _YELLOW if action == "insert_yellow_rectangle" else _BLUE
    elif action in _TABLES:
        cols, rows = _TABLES[action]
        # Keep the view from rendering an intermediate table during insertion.
        doc.lockControllers()
        try:
            table = doc.createInstance(_DRAW + "TableShape")
            page.add(table)
            table.Model.Rows.insertByIndex(1, rows - 1)
            table.Model.Columns.insertByIndex(1, cols - 1)
            table.Position = uno.createUnoStruct("com.sun.star.awt.Point", 16800, 8600)
            table.Size = uno.createUnoStruct("com.sun.star.awt.Size", 8500, 4000)
        finally:
            doc.unlockControllers()
        # Let pending layout work finish before the verifier closes the deck.
        doc.CurrentController.Frame.ContainerWindow.Toolkit.processEventsToIdle()
    elif action in _POLYGONS:
        shape = doc.createInstance(_DRAW + "PolyPolygonShape")
        page.add(shape)
        shape.PolyPolygon = (tuple(uno.createUnoStruct("com.sun.star.awt.Point",
                                                       17000 + x, 9500 + y)
                                   for x, y in _POLYGONS[action]),)
    else:
        raise ValueError("unknown Impress edit")


def check(doc, action):
    """Read back the actual slide order, objects, presentation and formatting."""
    pages = doc.DrawPages
    page = pages[0]
    if action == "reorder_slides":
        return (pages.Count == 2 and page.Name == "Appendix" and pages[1].Name == "Schedule"
                and pages[1][0].String == _TITLE)
    if page.Name == "Appendix":
        return False
    if action == "insert_blank_slide":
        return (pages.Count == 3 and pages[1].Name == "Appendix"
                and pages[2].Count == 0 and pages[2].Layout == 20)
    if action == "duplicate_slide":
        return (pages.Count == 3 and pages[1].Count == 4
                and pages[1][0].String == _TITLE and pages[1][1].String == _BODY
                and pages[1][2].ShapeType == _DRAW + "RectangleShape"
                and pages[1][3].ShapeType == _DRAW + "EllipseShape")
    if action == "copy_text_box_to_another_slide":
        return (pages.Count == 2 and pages[1].Count == 1 and pages[1][0].String == _BODY
                and page[1].String == _BODY and pages[1][0].CharHeight == page[1].CharHeight)
    if action == "hide_slide":
        return not page.Visible
    if action == "rename_slide_introduction":
        return page.Name == "Introduction"
    if action == "slide_numbers":
        return all(slide.IsPageNumberVisible for slide in pages)
    if action == "add_footer":
        return page.IsFooterVisible and page.FooterText == "Planning session"
    if action == "add_speaker_notes":
        return _notes(page).String == _NOTE
    if action == "insert_comment":
        comments = page.createAnnotationEnumeration()
        return comments.hasMoreElements() and comments.nextElement().TextRange.String == "Check the dates"
    if action == "loop_slideshow":
        return doc.Presentation.IsEndless
    if action == "auto_advance_one_second":
        return page.Change == 1 and page.Duration == 1
    if action == "wipe_transition":
        return page.TransitionType == 1 and page.Effect.value == "FADE_FROM_LEFT"
    if action in _BACKGROUND or action == "gradient_background":
        bg = page.Background
        if not bg:
            return False
        if action == "gradient_background":
            return bg.FillStyle.value == "GRADIENT"
        return bg.FillStyle.value == "SOLID" and bg.FillColor == _BACKGROUND[action]
    if action == "group_objects":
        if page.Count != 3:
            return False
        group = page.getByIndex(2)
        return (group.ShapeType == _DRAW + "GroupShape" and group.Count == 2
                and sorted(group.getByIndex(i).ShapeType for i in range(2))
                == [_DRAW + "EllipseShape", _DRAW + "RectangleShape"])
    if page.Count < 4:
        return False
    if action in _EDITS:
        index, attr, value = _EDITS[action]
        return getattr(page[index], attr) == value
    if action == "italic":
        return page[1].CharPosture.value == "ITALIC"
    if action in _ALIGN:
        a, b = page[2], page[3]
        if action == "align_objects_left":
            return a.Position.X == b.Position.X
        if action == "align_objects_right":
            return a.Position.X + a.Size.Width == b.Position.X + b.Size.Width
        return a.Position.Y == b.Position.Y
    if action == "gradient_fill_shape":
        return page[2].FillStyle.value == "GRADIENT"
    if page.Count != 5:
        return False
    added = page[4]
    if action == "insert_line":
        return added.ShapeType == _DRAW + "LineShape" and added.Size.Width > 0
    if action in ("insert_rectangle", "insert_yellow_rectangle"):
        color = _YELLOW if action == "insert_yellow_rectangle" else _BLUE
        return added.ShapeType == _DRAW + "RectangleShape" and added.FillColor == color
    if action in _TABLES:
        return (added.ShapeType == _DRAW + "TableShape"
                and (added.Model.Columns.Count, added.Model.Rows.Count) == _TABLES[action])
    if action in _POLYGONS:
        if added.ShapeType != _DRAW + "PolyPolygonShape":
            return False
        points = added.PolyPolygon[0]
        return tuple((p.X - 17000, p.Y - 9500) for p in points[:-1]) == _POLYGONS[action]
    raise ValueError("unknown Impress objective")
