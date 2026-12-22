import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from difflib import SequenceMatcher

from app.domain.entities import ImportReport, ProjectDraft, UnitDraft
from app.domain.enums import Source
from app.domain.repositories import UnitOfWork
from app.domain.services import normalize as N

# Field -> header names across report versions; "*" matches a header prefix.
COLUMNS = {
    'source': ('Nguồn',),
    'project': ('Dự án',),
    'zone': ('Phân khu',),
    'block': ('Tòa',),
    'floor': ('Tầng',),
    'code': ('Mã căn',),
    'type': ('Loại căn',),
    'dir': ('Hướng',),
    'area1': ('DT đất / Thông thủy (m²)',),
    'area2': ('DT XD / Tim tường (m²)',),
    'list_price': ('Giá bán niêm yết (VNĐ)',),
    'early_price': ('Giá thanh toán sớm (VNĐ)',),
    'loan_price': ('Giá vay (VNĐ)',),
    'tttd_price': ('Giá TTTĐ (VNĐ)',),
    'status': ('Trạng thái',),
    'handover': ('Tiêu chuẩn bàn giao',),
    'bank': ('Hỗ trợ ngân hàng',),
    'link': ('Link quỹ căn / bảng giá', 'Link bảng giá web nguồn*'),
    'recorded': ('Ngày ghi nhận',),
    'last_seen': ('Lần cuối thấy trên nguồn*',),
    'keep': ('Giữ lại(yes)/bỏ(no)', 'Giữ lại*'),
    'drive_folder': ('Thư mục Drive nội bộ*',),
    'project_drive': ('Drive dự án dùng chung',),
    'drive_file': ('File nội bộ*',),
    'drive_status': ('Tình trạng link/file Drive',),
    'stt': ('STT',),
}
REQUIRED = frozenset({'source', 'project', 'code', 'type', 'status'})
# Each platform's fund columns ("SalePro - Quỹ chéo") are kept together as labels.
FUND_PREFIXES = {'funds': ('HiSale - ', 'VHub - ', 'SalePro - ')}
SHEET = 'Chi_tiet_quy_can'
_SOURCES = {'HISALE': Source.HISALE.value, 'SALEPRO': Source.SALEPRO.value, 'VHUB': Source.VHUB.value}
_DRIVE_ID_RE = re.compile(r'(?:/folders/|/d/|[?&]id=)([\w-]{20,})')


def drive_id(value) -> str | None:
    """Folder or file id from a Drive/Docs link; None for other links."""
    text = N.to_text(value)
    if not text or 'google.com' not in text:
        return None
    match = _DRIVE_ID_RE.search(text)
    return match.group(1) if match else None


def to_unit(project_key: str, r: dict) -> UnitDraft:
    ut, beds = N.unit_type(r.get('type'))
    floor = N.to_int(r.get('floor'))
    floor = floor if floor is not None and -5 < floor < 200 else None
    low = N.is_low_rise(ut, floor)
    a1, a2 = N.to_dec(r.get('area1')), N.to_dec(r.get('area2'))
    lp, ep = N.to_int(r.get('list_price')), N.to_int(r.get('early_price'))
    loan, tttd = N.to_int(r.get('loan_price')), N.to_int(r.get('tttd_price'))
    funds = {str(k): str(v).strip() for k, v in (r.get('funds') or {}).items() if str(v).strip()}
    return UnitDraft(
        project_key=project_key,
        code=str(r['code']).strip(),
        unit_type=ut.value,
        unit_type_raw=N.to_text(r.get('type')),
        bedrooms=beds,
        status=N.unit_status(r.get('status')),
        source=_SOURCES.get(N.norm_text(r.get('source')), N.to_text(r.get('source')) or Source.OTHER.value),
        price_flag=N.price_flag(lp, ep, a1).value,
        zone=N.to_text(r.get('zone')),
        block=N.to_text(r.get('block')),
        floor=floor,
        directions=N.directions(r.get('dir')) or None,
        area_net=None if low else a1,
        area_gross=None if low else a2,
        land_area=a1 if low else None,
        build_area=a2 if low else None,
        list_price=lp if lp and lp >= 100_000_000 else None,
        early_price=ep,
        handover=N.to_text(r.get('handover')),
        bank_support=N.to_text(r.get('bank')),
        doc_link=N.to_text(r.get('link')),
        source_ref=N.to_text(r.get('stt')),
        source_recorded_at=N.excel_datetime(r.get('recorded')),
        loan_price=loan if loan and loan >= 100_000_000 else None,
        tttd_price=tttd if tttd and tttd >= 100_000_000 else None,
        fund_flags=funds,
        source_last_seen_at=N.excel_datetime(r.get('last_seen')),
        drive_folder_id=drive_id(r.get('drive_folder')),
        project_drive_id=drive_id(r.get('project_drive')),
        drive_file_id=drive_id(r.get('drive_file')),
        source_drive_id=drive_id(r.get('link')),
        drive_status=N.to_text(r.get('drive_status')),
        # "Giữ lại = no" rows stay in the database for reference but are hidden from search.
        is_public=N.norm_text(r.get('keep')) != 'NO',
    )


def _newer(a: UnitDraft, b: UnitDraft) -> bool:
    return b.source_recorded_at is None or (
        a.source_recorded_at is not None and a.source_recorded_at >= b.source_recorded_at
    )


_DRIVE_FIELDS = ('drive_folder_id', 'project_drive_id', 'drive_file_id', 'source_drive_id', 'drive_status')


def _drive_rank(u: UnitDraft) -> int:
    """How much usable media a row's Drive fields point at: synced photos, a main file, any folder, none."""
    status = N.norm_text(u.drive_status)
    if 'SUCCESS' in status:
        return 3
    if u.drive_file_id:
        return 2
    return 1 if 'PARTIAL' in status or u.drive_folder_id or u.source_drive_id else 0


def similar_names(names: dict[str, str], threshold: float = 0.88) -> list[tuple[str, str, float]]:
    flat = sorted((k, k.replace(' ', '')) for k in names)
    out = []
    for i, (k1, f1) in enumerate(flat):
        for k2, f2 in flat[i + 1 :]:
            r = SequenceMatcher(None, ''.join(sorted(f1)), ''.join(sorted(f2))).ratio()
            if r >= threshold and SequenceMatcher(None, f1, f2).ratio() >= 0.7:
                out.append((names[k1], names[k2], round(r, 3)))
    return out


def import_rows(
    rows: Iterable[dict],
    file_name: str,
    uow_factory: Callable[[], UnitOfWork],
    started_by: str = 'cli',
    *,
    hide_missing: bool = False,
) -> ImportReport:
    """Upsert the sheet's units. ``hide_missing`` hides (never deletes) units this sheet no longer lists."""
    report = ImportReport(kind='legacy_excel', file_name=file_name)
    names: dict[str, Counter] = defaultdict(Counter)
    units: dict[tuple[str, str], UnitDraft] = {}
    listed: dict[tuple[str, str], set[str]] = defaultdict(set)
    drive_best: dict[tuple[str, str], UnitDraft] = {}
    for n, r in enumerate(rows, start=2):
        report.rows += 1
        key = N.project_key(r.get('project'))
        if not key:
            report.errors.append({'row': n, 'error': 'missing project'})
            continue
        if not N.to_text(r.get('code')):
            report.errors.append({'row': n, 'error': 'missing unit code'})
            continue
        names[key][str(r['project']).strip()] += 1
        u = to_unit(key, r)
        k = (key, u.code.upper())
        listed[k].add(u.source)
        best = drive_best.get(k)
        if best is None or (_drive_rank(u), _newer(u, best)) > (_drive_rank(best), False):
            drive_best[k] = u
        if k not in units or _newer(u, units[k]):
            units[k] = u
    # The same unit listed on several platforms is one row; keep every platform as a label.
    # Drive media come from the row that has them: one platform's row may have photos, another's none.
    for k, u in units.items():
        u.listed_on = sorted(listed[k])
        for name in _DRIVE_FIELDS:
            setattr(u, name, getattr(drive_best[k], name))

    drafts = {
        key: ProjectDraft(key=key, name=c.most_common(1)[0][0], aliases=tuple(c), source='legacy_excel')
        for key, c in names.items()
    }
    with uow_factory() as uow:
        ids = {key: uow.projects.resolve(d) for key, d in drafts.items()}
        uow.units.upsert_many([(ids[u.project_key], u) for u in units.values()])
        if hide_missing:
            report.hidden_missing = uow.units.hide_except([(ids[u.project_key], u.code) for u in units.values()])
        report.units = len(units)
        report.projects = len(drafts)
        report.duplicates_merged = report.rows - len(report.errors) - len(units)
        report.price_flags = dict(Counter(u.price_flag for u in units.values()))
        report.unit_types_other = Counter(
            u.unit_type_raw for u in units.values() if u.unit_type == 'Khác' and u.unit_type_raw
        ).most_common(30)
        report.similar_project_names = similar_names({k: d.name for k, d in drafts.items()})
        uow.batches.add(report, started_by)
        uow.commit()
    return report
