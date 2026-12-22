"""Read-only API probe; writes source-linked evidence for location search QA."""

import argparse
import concurrent.futures
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

CASES = [
    ('city', 'Tìm nhà tại Hà Nội'),
    ('city', 'Tìm nhà tại Đà Nẵng'),
    ('province', 'Tìm nhà tại tỉnh Đồng Nai'),
    ('province', 'Tìm nhà tại tỉnh Lâm Đồng'),
    ('province', 'Tìm nhà tại tỉnh Quảng Ninh'),
    ('district', 'Tìm nhà tại quận Hoàn Kiếm, Hà Nội'),
    ('district', 'Tìm nhà tại quận Hải Châu, Đà Nẵng'),
    ('district', 'Tìm nhà tại huyện Đức Trọng, tỉnh Lâm Đồng'),
    ('ward', 'Tìm nhà tại phường Phương Liệt, Hà Nội'),
    ('ward', 'Tìm nhà tại phường Hòa Xuân, Đà Nẵng'),
    ('commune', 'Tìm nhà tại xã Long Đức, tỉnh Đồng Nai'),
    ('commune', 'Tìm nhà tại xã Hiệp An, tỉnh Lâm Đồng'),
    ('commune', 'Tìm nhà tại xã Đức Trọng, tỉnh Lâm Đồng'),
    ('town', 'Tìm nhà tại thị trấn Liên Nghĩa, huyện Đức Trọng, tỉnh Lâm Đồng'),
    ('ward_budget', 'Tìm nhà tại phường Phương Liệt, Hà Nội, dưới 3 tỷ, 2 phòng ngủ'),
]


def probe(case):
    level, query = case
    start = time.monotonic()
    url = 'http://127.0.0.1:8841/api/v1/listings/search?' + urllib.parse.urlencode({'q': query, 'limit': 3})
    try:
        with urllib.request.urlopen(url, timeout=150) as response:
            status, body = response.status, json.load(response)
    except urllib.error.HTTPError as exc:
        status, body = exc.code, json.loads(exc.read())
    except Exception as exc:
        status, body = 0, {'error': type(exc).__name__}
    row = {
        'level': level,
        'query': query,
        'status': status,
        'duration_s': round(time.monotonic() - start, 2),
        'response': body,
    }
    print(
        json.dumps(
            {'query': query, 'status': status, 'count': len(body.get('results', [])), 'duration_s': row['duration_s']},
            ensure_ascii=False,
        ),
        flush=True,
    )
    return row


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    parser.add_argument('--baseline', action='store_true')
    args = parser.parse_args()
    cases = [CASES[i] for i in (0, 7, 8, 10)] if args.baseline else CASES
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(probe, cases))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps({'checked_at': datetime.now(timezone.utc).isoformat(), 'cases': rows}, ensure_ascii=False, indent=2),
        encoding='utf-8',
    )
