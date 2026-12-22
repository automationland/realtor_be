from collections.abc import Iterator

import openpyxl


def read_sheet(
    path: str,
    sheet: str,
    columns: dict[str, tuple[str, ...]],
    *,
    required: frozenset[str] = frozenset(),
    prefixes: dict[str, tuple[str, ...]] | None = None,
) -> Iterator[dict]:
    """Yield one dict per non-empty row.

    ``columns`` maps a field to the header names it may have; a name ending in ``*`` matches by prefix
    (the sheet's headers change between report versions). ``prefixes`` collects every header that starts
    with one of the given prefixes into a ``{header: value}`` dict under that field (fund columns)."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows = wb[sheet].iter_rows(values_only=True)
    head = [str(h or '').strip() for h in next(rows)]

    def find(names: tuple[str, ...]) -> int | None:
        for name in names:
            for i, h in enumerate(head):
                if h == name or (name.endswith('*') and h.startswith(name[:-1])):
                    return i
        return None

    idx = {key: i for key, names in columns.items() if (i := find(names)) is not None}
    missing = sorted(required - idx.keys())
    if missing:
        raise ValueError(f'missing columns: {[columns[k][0] for k in missing]}')
    groups = {
        key: [(h, i) for i, h in enumerate(head) if h and any(h.startswith(p) for p in starts)]
        for key, starts in (prefixes or {}).items()
    }
    for row in rows:
        if any(v not in (None, '') for v in row):
            item = {k: row[i] if i < len(row) else None for k, i in idx.items()}
            for key, cells in groups.items():
                item[key] = {h: row[i] for h, i in cells if i < len(row) and row[i] not in (None, '')}
            yield item
