"""Run poster picking over many units: workers fetch and read images, one thread saves results."""

import hashlib
import logging
import time
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from app.application.media.unit_posters import PosterResult, UnitTarget

log = logging.getLogger(__name__)


def run(
    targets: list[UnitTarget],
    find: Callable[[UnitTarget], PosterResult],
    uow_factory,
    media_dir: Path,
    to_jpeg: Callable[[bytes], bytes],
    *,
    workers: int = 6,
    commit_every: int = 50,
) -> dict:
    folder = media_dir / 'photos' / 'unit'
    counts: Counter = Counter()
    started = time.monotonic()
    pending: list[PosterResult] = []

    def save(batch: list[PosterResult]) -> None:
        with uow_factory() as uow:
            for r in batch:
                t = r.target
                poster = None
                if r.poster:
                    data = to_jpeg(r.poster.data)
                    path = folder / str(t.project_id) / f'{t.unit_id}-{r.poster.file_id}.jpg'
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                    poster = {
                        'drive_file_id': r.poster.file_id,
                        'project_id': t.project_id,
                        'name': r.poster.name[:200],
                        'mime': 'image/jpeg',
                        'size': len(data),
                        'md5': hashlib.md5(data).hexdigest(),  # noqa: S324 - a content fingerprint, not security
                        'storage_path': str(path),
                        # OCR-picked posters are surer than ones a vision model said yes to.
                        'kind_confidence': 0.9 if r.via == 'ocr' else 0.75,
                    }
                root = t.folder_id or t.main_file_id
                uow.media.save_unit_poster(t.unit_id, root, r.status, r.files_seen, poster, r.error)
            uow.commit()

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(find, t) for t in targets]
        for n, fut in enumerate(as_completed(futures), start=1):
            r = fut.result()
            counts[r.status] += 1
            if r.via:
                counts[f'via_{r.via}'] += 1
            pending.append(r)
            if len(pending) >= commit_every:
                save(pending)
                pending = []
            if n % 200 == 0:
                rate = n / (time.monotonic() - started)
                log.info('posters %d/%d %s (%.1f units/s)', n, len(targets), dict(counts), rate)
    if pending:
        save(pending)
    return {'units': len(targets), **counts, 'seconds': round(time.monotonic() - started)}
