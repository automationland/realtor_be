from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from difflib import SequenceMatcher

from app.domain.entities import ImportReport, ProjectDraft, UnitDraft
from app.domain.enums import Source
from app.domain.repositories import UnitOfWork
from app.domain.services import normalize as N

COLUMNS = {
    'Nguồn': 'source',
    'Dự án': 'project',
    'Phân khu': 'zone',
    'Tòa': 'block',
    'Tầng': 'floor',
    'Mã căn': 'code',
    'Loại căn': 'type',
    'Hướng': 'dir',
    'DT đất / Thông thủy (m²)': 'area1',
    'DT XD / Tim tường (m²)': 'area2',
    'Giá bán niêm yết (VNĐ)': 'list_price',
    'Giá thanh toán sớm (VNĐ)': 'early_price',
    'Trạng thái': 'status',
    'Tiêu chuẩn bàn giao': 'handover',
    'Hỗ trợ ngân hàng': 'bank',
    'Link quỹ căn / bảng giá': 'link',
    'Ngày ghi nhận': 'recorded',
    'STT': 'stt',
}
SHEET = 'Chi_tiet_quy_can'
_SOURCES = {'HISALE': Source.HISALE.value, 'SALEPRO': Source.SALEPRO.value}


def to_unit(project_key: str, r: dict) -> UnitDraft:
    ut, beds = N.unit_type(r.get('type'))
    floor = N.to_int(r.get('floor'))
    floor = floor if floor is not None and -5 < floor < 200 else None
    low = N.is_low_rise(ut, floor)
    a1, a2 = N.to_dec(r.get('area1')), N.to_dec(r.get('area2'))
    lp, ep = N.to_int(r.get('list_price')), N.to_int(r.get('early_price'))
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
    )


def _newer(a: UnitDraft, b: UnitDraft) -> bool:
    return b.source_recorded_at is None or (
        a.source_recorded_at is not None and a.source_recorded_at >= b.source_recorded_at
    )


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
    rows: Iterable[dict], file_name: str, uow_factory: Callable[[], UnitOfWork], started_by: str = 'cli'
) -> ImportReport:
    report = ImportReport(kind='legacy_excel', file_name=file_name)
    names: dict[str, Counter] = defaultdict(Counter)
    units: dict[tuple[str, str], UnitDraft] = {}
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
        if k not in units or _newer(u, units[k]):
            units[k] = u

    drafts = {
        key: ProjectDraft(key=key, name=c.most_common(1)[0][0], aliases=tuple(c), source='legacy_excel')
        for key, c in names.items()
    }
    with uow_factory() as uow:
        ids = {key: uow.projects.resolve(d) for key, d in drafts.items()}
        uow.units.upsert_many([(ids[u.project_key], u) for u in units.values()])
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
