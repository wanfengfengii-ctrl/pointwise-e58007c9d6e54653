def plan_point(layout, palette, cell, color):
    target = layout.require_cell(cell, paintable=True)
    palette.require_color(color)
    return (target,)
