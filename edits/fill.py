from collections import deque


def plan_fill(layout, palette, pixels, seed, color):
    seed = layout.require_cell(seed, paintable=True)
    palette.require_color(color)
    row, column = seed
    source_color = pixels[row][column]
    reached = {seed}
    pending = deque([seed])
    while pending:
        for neighbor in layout.iter_neighbors(pending.popleft()):
            if neighbor in reached or layout.is_protected(neighbor):
                continue
            row, column = neighbor
            if pixels[row][column] == source_color:
                reached.add(neighbor)
                pending.append(neighbor)
    return tuple(sorted(reached))
