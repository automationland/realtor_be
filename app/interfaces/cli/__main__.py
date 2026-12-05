import argparse
import json
import sys
from dataclasses import asdict

from app.infrastructure.logging import setup_logging


def _print(obj) -> None:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def main(argv=None) -> None:
    setup_logging()
    ap = argparse.ArgumentParser(prog='python -m app.interfaces.cli')
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('import-legacy')
    p.add_argument('path')
    sub.add_parser('stats')
    geo = sub.add_parser('geocode-projects')
    geo.add_argument('--limit', type=int)
    geo.add_argument('--provider', choices=['auto', 'goong', 'photon', 'nominatim'], default='auto')
    faq = sub.add_parser('faq-import')
    faq.add_argument('--source-dir', required=True)
    faq.add_argument('--apply', action='store_true', help='Persist rows and Qdrant vectors; default is a dry run.')
    faq.add_argument('--stage-only', action='store_true', help='Persist canonical PostgreSQL rows as pending without loading a model.')
    worker = sub.add_parser('knowledge-worker')
    worker.add_argument('--once', action='store_true', help='Process at most one queued document and exit.')
    worker.add_argument('--poll-interval', type=float, default=3.0)
    a = ap.parse_args(argv)

    from app.infrastructure.db.repositories import SqlUnitOfWork

    if a.cmd == 'import-legacy':
        from app.application.property.importing import legacy_excel
        from app.infrastructure.excel.legacy_reader import read_sheet

        rows = read_sheet(a.path, legacy_excel.SHEET, legacy_excel.COLUMNS)
        report = asdict(legacy_excel.import_rows(rows, a.path.rsplit('/', 1)[-1], SqlUnitOfWork))
        report['errors'] = len(report['errors'])
        _print(report)
    elif a.cmd == 'stats':
        from app.application.platform.stats import data_summary

        _print(data_summary(SqlUnitOfWork))
    elif a.cmd == 'geocode-projects':
        from app.application.property.geocode_projects import run

        provider = a.provider
        if provider == 'auto':
            from app.infrastructure.geo.goong import default_geocoder

            geocoder, provider = default_geocoder()
        elif provider == 'goong':
            from app.infrastructure.geo.goong import goong_geocoder

            geocoder = goong_geocoder()
            if geocoder is None:
                raise SystemExit('GOONG_API_KEY is empty in deploy/.env')
        elif provider == 'photon':
            from app.infrastructure.geo.photon import photon_geocoder as geocoder
        else:
            from app.infrastructure.geo.nominatim import nominatim_geocoder as geocoder
        _print(run(SqlUnitOfWork, geocoder, provider, a.limit))
    elif a.cmd == 'faq-import':
        from app.infrastructure.knowledge.faq_ingestion import import_faq_documents

        _print(import_faq_documents(a.source_dir, apply=a.apply, stage_only=a.stage_only))
    elif a.cmd == 'knowledge-worker':
        from app.infrastructure.jobs.knowledge_ingest import run_knowledge_worker

        _print({'jobs_attempted': run_knowledge_worker(once=a.once, poll_seconds=max(0.5, a.poll_interval))})


if __name__ == '__main__':
    main()
