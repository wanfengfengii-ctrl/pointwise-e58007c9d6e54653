def changed_cells(layout, base, candidate):
    return tuple(
        (row, column)
        for row, column in layout.iter_cells()
        if base[row][column] != candidate[row][column]
    )
