import argparse
import json
from dataclasses import asdict

from app.infrastructure.logging import setup_logging


def _print(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def main(argv=None) -> None:
    setup_logging()
    ap = argparse.ArgumentParser(prog='python -m app.interfaces.cli')
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('import-legacy')
    p.add_argument('path')
    sub.add_parser('stats')
    a = ap.parse_args(argv)

    from app.infrastructure.db.repositories import SqlUnitOfWork

    if a.cmd == 'import-legacy':
        from app.application.importing import legacy_excel
        from app.infrastructure.excel.legacy_reader import read_sheet

        rows = read_sheet(a.path, legacy_excel.SHEET, legacy_excel.COLUMNS)
        report = asdict(legacy_excel.import_rows(rows, a.path.rsplit('/', 1)[-1], SqlUnitOfWork))
        report['errors'] = len(report['errors'])
        _print(report)
    elif a.cmd == 'stats':
        from app.application.stats import data_summary

        _print(data_summary(SqlUnitOfWork))


if __name__ == '__main__':
    main()
