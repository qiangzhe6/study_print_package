import re
from itertools import chain


_DESCRIPTION_CELL = re.compile(r"^[\u4e00-\u9fff（）()、/：:\s]+$")


def data_rows_after_header(rows):
    """Return data rows and their physical first data row, skipping V1.2 Chinese header notes only when present."""
    second_row = next(rows, None)
    if second_row is None:
        return rows, 2
    first_cell = second_row[0] if second_row else None
    if isinstance(first_cell, str) and _DESCRIPTION_CELL.fullmatch(first_cell.strip()):
        return rows, 3
    return chain((second_row,), rows), 2
