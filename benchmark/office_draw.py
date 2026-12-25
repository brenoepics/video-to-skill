"""Bounded transfer tasks against an in-memory LibreOffice Draw document."""

# The first five demonstrations are reserved for development.
CASES = {
    45823: "draw_blue_hexagon",
    56471: "draw_three_circles",
    67420: "rotate_clockwise_90",
    69813: "fill_yellow",
    90259: "rotate_text_30",
    106346: "draw_rounded_rectangle",
    106351: "page_width_25_cm",
    45791: "draw_rounded_rectangle",
    45795: "draw_rectangle",
    45810: "draw_rectangle",
    45817: "insert_text_box",
    45862: "add_text_in_rectangle",
    45873: "draw_triangle",
    45879: "draw_block_arrow",
    45880: "draw_circle_inside_rectangle",
    45891: "draw_ellipse",
    56468: "draw_circle",
    56469: "draw_square",
    56470: "draw_line",
    56473: "draw_two_overlapping_circles",
    56476: "draw_star",
    56487: "draw_three_ellipses",
    56488: "shrink_square",
    56489: "gradient_fill_square",
    67421: "rotate_counterclockwise_90",
    67424: "duplicate_ellipse_twice",
    67425: "enlarge_proportionally",
    67427: "fill_grey",
    67429: "dash_border",
    67431: "group_square_and_circle",
    69800: "draw_line",
    69801: "draw_rounded_rectangle",
    69802: "insert_text_box",
    69803: "draw_triangle",
    69804: "shadow_square",
    69808: "shape_width_5_10_cm",
    69814: "draw_star",
    69815: "line_width_0_10_cm",
    69817: "rotate_rectangle_90_52",
    69818: "duplicate_ellipse",
    69819: "lock_rectangle",
    69823: "page_width_21_40_cm",
    90254: "resize_page_a3",
    90255: "duplicate_square",
    90258: "shadow_text",
    90269: "draw_chevron",
    90272: "shadow_text",
    90273: "shadow_rectangle",
    90289: "delete_layer",
    90297: "rotate_clockwise_15",
    90301: "line_transparency_50",
    90304: "page_width_49_70_cm",
    90305: "draw_gradient_rectangle",
    90314: "lock_rectangle",
    90325: "duplicate_arrow_rotate_180",
}

_BLUE = 0x3465A4
_MESSAGE = "North field"
_SPARE = "Spare annotation layer"
_SERVICE = "com.sun.star.drawing."
# Polygon coordinates and all distances are in 1/100 mm.
_ARROW = ((0, 600), (1800, 600), (1800, 0), (3000, 1200),
          (1800, 2400), (1800, 1800), (0, 1800))
_PATHS = {
    "draw_block_arrow": _ARROW,
    "draw_blue_hexagon": ((0, 1200), (700, 0), (2300, 0), (3000, 1200),
                          (2300, 2400), (700, 2400)),
    "draw_triangle": ((0, 2400), (1500, 0), (3000, 2400)),
    "draw_chevron": ((0, 0), (1600, 0), (3000, 1200), (1600, 2400), (0, 2400), (1400, 1200)),
    "draw_star": ((1500, 0), (1850, 1000), (3000, 1000), (2100, 1660),
                  (2420, 2750), (1500, 2100), (580, 2750), (900, 1660),
                  (0, 1000), (1150, 1000)),
}
# Several tasks change only one native property on an existing shape.
_EDITS = {
    "rotate_clockwise_90": (0, "RotateAngle", 27000),
    "rotate_counterclockwise_90": (0, "RotateAngle", 9000),
    "rotate_clockwise_15": (0, "RotateAngle", 34500),
    "rotate_rectangle_90_52": (0, "RotateAngle", 9052),
    "rotate_text_30": (4, "RotateAngle", 3000),
    "add_text_in_rectangle": (0, "String", _MESSAGE),
    "shadow_rectangle": (0, "Shadow", True),
    "shadow_square": (1, "Shadow", True),
    "shadow_text": (4, "Shadow", True),
    "lock_rectangle": (0, "MoveProtect", True),
    "fill_yellow": (0, "FillColor", 0xFFFF00),
    "fill_grey": (0, "FillColor", 0x808080),
    "line_width_0_10_cm": (0, "LineWidth", 100),
    "line_transparency_50": (0, "LineTransparence", 50),
}
_WIDTHS = {"page_width_25_cm": 25000, "page_width_21_40_cm": 21400,
           "page_width_49_70_cm": 49700}


def _add(doc, kind, x, y, width=0, height=0, path=None):
    import uno

    shape = doc.createInstance(_SERVICE + kind + "Shape")
    doc.DrawPages[0].add(shape)
    if path:
        shape.PolyPolygon = (tuple(uno.createUnoStruct("com.sun.star.awt.Point", x + u, y + v)
                                   for u, v in path),)
    else:
        shape.Position = uno.createUnoStruct("com.sun.star.awt.Point", x, y)
        shape.Size = uno.createUnoStruct("com.sun.star.awt.Size", width, height)
    if kind not in ("Line", "Text"):
        shape.FillStyle = uno.Enum(_SERVICE + "FillStyle", "SOLID")
        shape.FillColor = _BLUE
    return shape


def setup(doc):
    """Give every trial the same new diagram, with no hint about the target."""
    page = doc.DrawPages[0]
    page.Width, page.Height = 21000, 29700
    _add(doc, "Rectangle", 2000, 2000, 4000, 3000)
    _add(doc, "Rectangle", 8000, 2000, 2500, 2500)
    _add(doc, "Ellipse", 12500, 2000, 2000, 2000)
    _add(doc, "Ellipse", 2000, 7000, 3000, 1800)
    _add(doc, "Text", 8000, 7000, 3600, 1200).String = "Site plan"
    _add(doc, "PolyPolygon", 13000, 7000, path=_ARROW)
    layers = doc.LayerManager
    layers.insertNewByIndex(layers.Count).Name = _SPARE


def apply(doc, action):
    """Apply a single allowlisted drawing operation to the in-memory document."""
    import uno

    page = doc.DrawPages[0]
    if action in _EDITS:
        index, prop, value = _EDITS[action]
        setattr(page[index], prop, value)
    elif action in _WIDTHS:
        page.Width = _WIDTHS[action]
    elif action == "resize_page_a3":
        page.Width, page.Height = 29700, 42000
    elif action == "delete_layer":
        layers = doc.LayerManager
        layers.remove(layers.getByName(_SPARE))
    elif action == "group_square_and_circle":
        ctx = uno.getComponentContext()
        group = ctx.ServiceManager.createInstanceWithContext(_SERVICE + "ShapeCollection", ctx)
        group.add(page[1])
        group.add(page[2])
        page.group(group)
    elif action == "gradient_fill_square":
        page[1].FillStyle = uno.Enum(_SERVICE + "FillStyle", "GRADIENT")
    elif action == "dash_border":
        page[0].LineStyle = uno.Enum(_SERVICE + "LineStyle", "DASH")
    elif action == "shrink_square":
        page[1].Size = uno.createUnoStruct("com.sun.star.awt.Size", 1500, 1500)
    elif action in ("enlarge_proportionally", "shape_width_5_10_cm"):
        size = (6000, 4500) if action == "enlarge_proportionally" else (5100, 3000)
        page[0].Size = uno.createUnoStruct("com.sun.star.awt.Size", *size)
    elif action in _PATHS:
        _add(doc, "PolyPolygon", 2000, 13000, path=_PATHS[action])
    elif action in ("duplicate_square", "duplicate_ellipse", "duplicate_ellipse_twice",
                    "duplicate_arrow_rotate_180"):
        source = page[{"duplicate_square": 1, "duplicate_arrow_rotate_180": 5}.get(action, 3)]
        for i in range(2 if action == "duplicate_ellipse_twice" else 1):
            kind = source.ShapeType.removeprefix(_SERVICE).removesuffix("Shape")
            pos, size = source.Position, source.Size
            path = None
            if kind == "PolyPolygon":
                path = tuple((p.X - pos.X, p.Y - pos.Y) for p in source.PolyPolygon[0][:-1])
            copy = _add(doc, kind, 2000 + i * 4500, 13000, size.Width, size.Height, path)
            copy.FillColor, copy.LineColor = source.FillColor, source.LineColor
            if action == "duplicate_arrow_rotate_180":
                copy.RotateAngle = 18000
    elif action == "insert_text_box":
        _add(doc, "Text", 2000, 13000, 5000, 1200).String = _MESSAGE
    elif action == "draw_line":
        _add(doc, "Line", 2000, 13000, 6000, 1000)
    elif action in ("draw_rectangle", "draw_gradient_rectangle", "draw_rounded_rectangle"):
        obj = _add(doc, "Rectangle", 2000, 13000, 3800, 2100)
        if action == "draw_rounded_rectangle":
            obj.CornerRadius = 500
        if action == "draw_gradient_rectangle":
            obj.FillStyle = uno.Enum(_SERVICE + "FillStyle", "GRADIENT")
    elif action == "draw_square":
        _add(doc, "Rectangle", 2000, 13000, 2600, 2600)
    elif action == "draw_circle_inside_rectangle":
        _add(doc, "Ellipse", 3000, 2500, 2000, 2000)
    elif action == "draw_two_overlapping_circles":
        for x in (2000, 3500):
            _add(doc, "Ellipse", x, 13000, 2400, 2400)
    elif action in ("draw_circle", "draw_three_circles", "draw_ellipse", "draw_three_ellipses"):
        for i in range(3 if "three" in action else 1):
            _add(doc, "Ellipse", 2000 + i * 4500, 13000, 2400, 2400 if "circle" in action else 1500)
    else:
        raise ValueError("unknown Draw operation")


def _bounds(shape):
    pos, size = shape.Position, shape.Size
    return pos.X, pos.Y, size.Width, size.Height


def _outline(shape):
    if shape.ShapeType != _SERVICE + "PolyPolygonShape":
        return ()
    points = shape.PolyPolygon[0]
    x, y = min(p.X for p in points), min(p.Y for p in points)
    return tuple((p.X - x, p.Y - y) for p in points[:-1])


def check(doc, action):
    """Query visible effects, reading only the live Draw page and layer model."""
    page = doc.DrawPages[0]
    count = page.Count
    if action == "group_square_and_circle":
        if count != 5:
            return False
        groups = [s for s in page if s.ShapeType == _SERVICE + "GroupShape"]
        return (len(groups) == 1 and groups[0].Count == 2
                and {_bounds(s)[2:] for s in groups[0]} == {(2500, 2500), (2000, 2000)})
    if count == 6:
        if action in _EDITS:
            index, prop, expected = _EDITS[action]
            return getattr(page[index], prop) == expected
        if action in _WIDTHS:
            return page.Width == _WIDTHS[action] and page.Height == 29700
        if action == "resize_page_a3":
            return page.Width == 29700 and page.Height == 42000
        if action == "delete_layer":
            return not doc.LayerManager.hasByName(_SPARE)
        if action == "gradient_fill_square":
            return page[1].FillStyle.value == "GRADIENT"
        if action == "dash_border":
            return page[0].LineStyle.value == "DASH"
        if action == "shrink_square":
            return _bounds(page[1])[2:] == (1500, 1500)
        if action == "enlarge_proportionally":
            return _bounds(page[0])[2:] == (6000, 4500)
        if action == "shape_width_5_10_cm":
            return _bounds(page[0])[2:] == (5100, 3000)
        return False

    added = [page[i] for i in range(6, count)]
    if not added:
        return False
    shape = added[0]
    if action in ("draw_three_circles", "draw_three_ellipses", "draw_two_overlapping_circles",
                  "duplicate_ellipse_twice"):
        expected = 3 if action.startswith("draw_three") else 2
        if len(added) != expected or any(s.ShapeType != _SERVICE + "EllipseShape" for s in added):
            return False
        boxes = [_bounds(s) for s in added]
        if action == "draw_two_overlapping_circles":
            return (all(w == h for _, _, w, h in boxes) and boxes[0][1] == boxes[1][1]
                    and 0 < abs(boxes[1][0] - boxes[0][0]) < boxes[0][2])
        if action == "duplicate_ellipse_twice":
            # Keep a strong UNO reference during both comparisons. Repeated
            # page indexing can surface a transient default-sized proxy.
            source = page.getByIndex(3)
            size = _bounds(source)[2:]
            return (size == (3000, 1800) and all(box[2:] == size for box in boxes)
                    and boxes[0] != boxes[1])
        return (len(set(boxes)) == 3 and all(s.FillColor == _BLUE for s in added)
                and all((w == h) == (action == "draw_three_circles") for _, _, w, h in boxes))
    if len(added) != 1:
        return False
    kind = shape.ShapeType
    x, y, width, height = _bounds(shape)
    if action in _PATHS:
        return _outline(shape) == _PATHS[action] and shape.FillColor == _BLUE
    if action == "duplicate_arrow_rotate_180":
        return (_outline(shape) == tuple((3000 - u, 2400 - v) for u, v in _outline(page[5]))
                and shape.RotateAngle == 18000)
    if action in ("duplicate_square", "duplicate_ellipse"):
        source = page[1 if action == "duplicate_square" else 3]
        return (kind == source.ShapeType and (width, height) == _bounds(source)[2:]
                and source.FillColor == shape.FillColor and (x, y) != _bounds(source)[:2])
    if action == "insert_text_box":
        return kind == _SERVICE + "TextShape" and shape.String == _MESSAGE
    if action == "draw_line":
        return kind == _SERVICE + "LineShape" and width > 0
    if kind == _SERVICE + "RectangleShape":
        if action == "draw_square":
            return width == height and (width, height) != _bounds(page[1])[2:]
        if action == "draw_gradient_rectangle":
            return shape.FillStyle.value == "GRADIENT"
        if action == "draw_rounded_rectangle":
            return shape.CornerRadius > 0
        return (action == "draw_rectangle" and shape.CornerRadius == 0
                and shape.FillStyle.value == "SOLID" and width != height)
    if kind == _SERVICE + "EllipseShape":
        if action == "draw_ellipse":
            return width != height and (width, height) != _bounds(page[3])[2:]
        left, top, w, h = _bounds(page[0])
        inside = left <= x and top <= y and x + width <= left + w and y + height <= top + h
        return (width == height and action in ("draw_circle_inside_rectangle", "draw_circle")
                and inside == (action == "draw_circle_inside_rectangle"))
    return False
