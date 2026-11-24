from collections.abc import Iterator

import openpyxl


def read_sheet(path: str, sheet: str, columns: dict[str, str]) -> Iterator[dict]:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows = wb[sheet].iter_rows(values_only=True)
    head = [str(h or '').strip() for h in next(rows)]
    missing = [c for c in columns if c not in head]
    if missing:
        raise ValueError(f'missing columns: {missing}')
    idx = {columns[h]: i for i, h in enumerate(head) if h in columns}
    for row in rows:
        if any(v not in (None, '') for v in row):
            yield {k: row[i] for k, i in idx.items()}
