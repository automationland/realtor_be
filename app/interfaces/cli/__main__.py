import argparse
import json
import logging
import sys
from dataclasses import asdict

from app.infrastructure.logging import setup_logging


def _print(obj) -> None:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def _known_addresses(path: str | None) -> dict | None:
    if not path:
        return None
    with open(path, encoding='utf-8') as f:
        rows = json.load(f)['results']
    return {r['project']: r['address'] for r in rows if r.get('address')}


def main(argv=None) -> None:
    setup_logging()
    ap = argparse.ArgumentParser(prog='python -m app.interfaces.cli')
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('import-legacy')
    p.add_argument('path')
    p.add_argument(
        '--hide-missing', action='store_true', help='Hide (not delete) units that this sheet no longer lists.'
    )
    sub.add_parser('stats')
    posters = sub.add_parser('sync-unit-posters', help="Pick each unit's info poster from its public Drive folder.")
    posters.add_argument('--limit', type=int)
    posters.add_argument('--workers', type=int, default=6)
    posters.add_argument('--no-ai', action='store_true', help='OCR only; never ask Gemini about unsure images.')
    posters.add_argument('--retry-errors', action='store_true', help='Also recheck folders that failed before.')
    geo = sub.add_parser('geocode-projects')
    geo.add_argument('--limit', type=int)
    geo.add_argument('--provider', choices=['auto', 'goong', 'photon', 'nominatim'], default='auto')
    addr = sub.add_parser(
        'research-project-addresses', help='Find addresses of projects without a location on the web, then geocode.'
    )
    addr.add_argument('--limit', type=int)
    addr.add_argument('--apply', action='store_true', help='Save addresses and pins; default is a dry run.')
    addr.add_argument('--addresses', help='JSON output of an earlier run: reuse its addresses, redo only geocoding.')
    faq = sub.add_parser('faq-import')
    faq.add_argument('--source-dir', required=True)
    faq.add_argument('--apply', action='store_true', help='Persist rows and Qdrant vectors; default is a dry run.')
    faq.add_argument(
        '--stage-only',
        action='store_true',
        help='Persist canonical PostgreSQL rows as pending without loading a model.',
    )
    worker = sub.add_parser('knowledge-worker')
    worker.add_argument('--once', action='store_true', help='Process at most one queued document and exit.')
    worker.add_argument('--poll-interval', type=float, default=3.0)
    parcel = sub.add_parser('parcel-add', help='Attach a land parcel read from a certificate photo to a web listing.')
    parcel.add_argument('spec', help='JSON file: {"listing": {...}, "parcel": {...}, "source_image": "..."}')
    jobs = sub.add_parser('jobs')
    jsub = jobs.add_subparsers(dest='jobs_cmd', required=True)
    jsub.add_parser('list')
    jrun = jsub.add_parser('run')
    jrun.add_argument('name')
    jrun.add_argument('--max-projects', type=int)
    jhist = jsub.add_parser('history')
    jhist.add_argument('--name')
    jhist.add_argument('--limit', type=int, default=20)
    jsched = jsub.add_parser('scheduler')
    jsched.add_argument('--once', action='store_true')
    jsched.add_argument('--poll-interval', type=float, default=60.0)
    a = ap.parse_args(argv)

    from app.infrastructure.db.repositories import SqlUnitOfWork

    if a.cmd == 'import-legacy':
        from app.application.property.importing import legacy_excel
        from app.infrastructure.excel.legacy_reader import read_sheet

        rows = read_sheet(
            a.path,
            legacy_excel.SHEET,
            legacy_excel.COLUMNS,
            required=legacy_excel.REQUIRED,
            prefixes=legacy_excel.FUND_PREFIXES,
        )
        report = asdict(
            legacy_excel.import_rows(rows, a.path.rsplit('/', 1)[-1], SqlUnitOfWork, hide_missing=a.hide_missing)
        )
        report['errors'] = len(report['errors'])
        _print(report)
    elif a.cmd == 'sync-unit-posters':
        from functools import partial
        from pathlib import Path

        from app.application.media import sync_unit_posters
        from app.application.media.unit_posters import WHITE_MAX, UnitTarget, find_poster
        from app.infrastructure.config import get_settings
        from app.infrastructure.drive.public_drive import PublicDrive
        from app.infrastructure.ocr.image_facts import read_facts, to_jpeg

        logging.getLogger('httpx').setLevel(logging.WARNING)
        settings = get_settings()
        ai = None
        if not a.no_ai:
            from app.infrastructure.llm.poster_check import GeminiPosterCheck

            ai = GeminiPosterCheck(settings.gemini_api_key, settings.poster_check_model)
        with SqlUnitOfWork() as uow:
            targets = [UnitTarget(**t) for t in uow.media.unit_poster_targets(a.limit, retry_errors=a.retry_errors)]
        drive = PublicDrive()
        find = partial(
            find_poster, drive=drive, read_facts=partial(read_facts, ocr_if_white_below=WHITE_MAX), ai_check=ai
        )
        _print(
            sync_unit_posters.run(targets, find, SqlUnitOfWork, Path(settings.media_dir), to_jpeg, workers=a.workers)
        )
    elif a.cmd == 'stats':
        from app.application.platform.stats import data_summary

        _print(data_summary(SqlUnitOfWork))
    elif a.cmd == 'research-project-addresses':
        from app.application.property.project_addresses import run
        from app.infrastructure.config import get_settings
        from app.infrastructure.geo.nominatim import nominatim_geocoder
        from app.infrastructure.geo.photon import photon_geocoder
        from app.infrastructure.llm.address_extract import GeminiAddressReader
        from app.infrastructure.websearch.tavily import TavilySearch

        s = get_settings()
        if not s.tavily_api_key:
            raise SystemExit('TAVILY_API_KEY is empty in deploy/.env')
        logging.basicConfig(level=logging.INFO, format='%(message)s')
        logging.getLogger('httpx').setLevel(logging.WARNING)
        out = run(
            SqlUnitOfWork,
            TavilySearch(s.tavily_api_key, timeout=20),
            GeminiAddressReader(
                [s.gemini_api_key, s.gemini_api_key_1],
                [s.address_reader_model, *filter(None, s.address_reader_fallbacks.split(','))],
            ),
            [nominatim_geocoder, photon_geocoder],
            limit=a.limit,
            apply=a.apply,
            known=_known_addresses(a.addresses),
        )
        print(json.dumps(out, ensure_ascii=False, indent=1))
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
    elif a.cmd == 'parcel-add':
        from app.application.housing.parcels import attach, parcel_from_spec
        from app.infrastructure.config import get_settings

        with open(a.spec, encoding='utf-8') as fh:
            spec = json.load(fh)
        p = parcel_from_spec(spec['parcel'])
        _print(attach(SqlUnitOfWork, spec['listing'], p, spec.get('source_image'), get_settings().web_listing_ttl_days))
    elif a.cmd == 'faq-import':
        from app.infrastructure.knowledge.faq_ingestion import import_faq_documents

        _print(import_faq_documents(a.source_dir, apply=a.apply, stage_only=a.stage_only))
    elif a.cmd == 'knowledge-worker':
        from app.infrastructure.jobs.knowledge_ingest import run_knowledge_worker

        _print({'jobs_attempted': run_knowledge_worker(once=a.once, poll_seconds=max(0.5, a.poll_interval))})

    elif a.cmd == 'jobs':
        from app.interfaces.jobs.base import run_job
        from app.interfaces.jobs.registry import JOBS, schedule_of

        if a.jobs_cmd == 'list':
            _print(
                [
                    {
                        'name': j.name,
                        'schedule': schedule_of(j).describe() if schedule_of(j) else 'off',
                        'description': j.description,
                    }
                    for j in JOBS.values()
                ]
            )
        elif a.jobs_cmd == 'run':
            if a.name not in JOBS:
                raise SystemExit(f'Unknown job {a.name}; choose from {", ".join(JOBS)}')
            _print(run_job(JOBS[a.name], 'manual', {'max_projects': a.max_projects}))
        elif a.jobs_cmd == 'history':
            with SqlUnitOfWork() as uow:
                _print(uow.job_runs.recent(a.name, a.limit))
        else:
            from app.interfaces.jobs.scheduler import run_scheduler

            run_scheduler(max(5.0, a.poll_interval), a.once)


if __name__ == '__main__':
    main()
