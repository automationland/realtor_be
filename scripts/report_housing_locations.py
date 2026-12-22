"""Audit recorded live responses against their own scope and source evidence."""
# Report paragraphs and Markdown source links intentionally retain full lines.
# ruff: noqa: E501

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.application.housing.web_search import _matches_property_type, _requested_property_type  # noqa: E402
from app.domain.housing.location import area_matches, extract_requested_area, location_parts  # noqa: E402


def audit(case):
    response = case['response']
    trace = response.get('retrieval') or {}
    issues = []
    area = extract_requested_area(case['query'])
    if case['status'] != 200:
        issues.append('upstream_error')
    elif trace.get('requested_area') != area:
        issues.append('scope_changed')
    for row in response.get('results', []):
        evidence = row.get('location_evidence') or {}
        quote = evidence.get('evidence_text') or ''
        field = evidence.get('source_field')
        if evidence.get('source_url') != row['url']:
            issues.append('wrong_source_url')
        if evidence.get('matched_parts') != location_parts(area):
            issues.append('incorrect_matched_parts')
        if not area_matches(quote, area):
            issues.append('location_not_supported_by_quote')
        expected = {
            'address': row.get('address') or '',
            'title': row['title'],
            'title_address': f'{row["title"]}, {row.get("address") or ""}',
        }
        own_text = row.get('snippet', '') if field in {'listing_text', 'catalog_card'} else expected.get(field, '')
        if not quote or quote not in own_text:
            issues.append('quote_not_in_own_source_fields')
        if not _matches_property_type(row, _requested_property_type(case['query'])):
            issues.append('wrong_property_type')
        if not row.get('images'):
            issues.append('missing_photos')
        coordinates = row.get('coordinates')
        if coordinates and not area_matches(coordinates['display_name'], area):
            issues.append('coordinate_scope_mismatch')
    case['audit_issues'] = list(dict.fromkeys(issues))
    return case


if __name__ == '__main__':
    folder = ROOT / 'docs/testing'
    data = json.loads((folder / 'location-live-verified-2026-12-14.json').read_text(encoding='utf-8'))
    rerun = json.loads((folder / 'location-live-recheck-2026-12-14.json').read_text(encoding='utf-8'))
    replacements = {case['query']: case for case in rerun['cases']}
    cases = []
    for original in data['cases']:
        case = replacements.get(original['query'], original)
        if case is not original:
            case['earlier_status'] = original['status']
            case['earlier_count'] = len(original['response'].get('results', []))
        cases.append(audit(case))
    positive = sum(bool(case['response'].get('results')) for case in cases)
    returned = sum(len(case['response'].get('results', [])) for case in cases)
    issues = sum(bool(case['audit_issues']) for case in cases)
    (folder / 'location-audit-2026-12-14.json').write_text(
        json.dumps(
            {
                'cases': cases,
                'positive_cases': positive,
                'returned_listings': returned,
                'cases_with_audit_issues': issues,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding='utf-8',
    )
    lines = [
        '# Kiểm thử phạm vi tìm nhà và truy xuất nguồn — 14/12/2026',
        '',
        f'Đã chạy {len(cases)} ca API thực tại http://127.0.0.1:8841, gồm 5 tỉnh/thành và các cấp quận/huyện, phường/xã, thị trấn; thêm một ca ngân sách/số phòng.',
        '',
        f'- {positive} ca có kết quả, {len(cases) - positive} ca chưa có tin đủ chứng cứ/tiêu chí.',
        f'- Tổng {returned} tin trả về; {issues} ca có lỗi khi đối chiếu URL, trích đoạn, địa bàn, loại nhà và ảnh theo dữ liệu nguồn đã lưu.',
        '- Một ca xã Đức Trọng ban đầu lỗi nguồn HTTP 502; thử lại thành công. Bản ghi trước và sau đều được giữ.',
        '- 105 kiểm thử Python/housing/API và 25 kiểm thử frontend qua; Ruff và kiểm tra cú pháp JavaScript qua.',
        '',
        '| Yêu cầu | HTTP | Số tin | Số có tọa độ | Kết luận truy xuất |',
        '|---|---:|---:|---:|---|',
    ]
    for case in cases:
        response = case['response']
        rows = response.get('results', [])
        trace = response.get('retrieval') or {}
        excluded = trace.get('excluded_counts') or {}
        if rows:
            reason = 'Có URL và chứng cứ địa bàn trong nội dung nguồn'
        elif not trace.get('raw_count'):
            reason = 'Chưa bóc tách được tin riêng đủ trường từ nguồn'
        else:
            reason = (
                ', '.join(
                    f'{value} {label}'
                    for key, label in [
                        ('location_unconfirmed', 'ứng viên thiếu chứng cứ đúng địa bàn'),
                        ('criteria_mismatch', 'ứng viên không đủ ngân sách/số phòng'),
                        ('missing_photos', 'ứng viên thiếu ảnh riêng'),
                    ]
                    if (value := excluded.get(key))
                )
                or 'Chưa có tin đủ tiêu chí'
            )
        lines.append(
            f'| {case["query"].removeprefix("Tìm nhà tại ")} | {case["status"]} | {len(rows)} | '
            f'{sum(bool(row.get("coordinates")) for row in rows)} | {reason} |'
        )
    lines += [
        '',
        '## Sửa đã thực hiện',
        '',
        '- Giữ toàn bộ chuỗi địa bàn sau dấu phẩy; chuẩn hóa tỉnh, quận/huyện, phường/xã, thị trấn và cách viết tắt.',
        '- Giữ tỉnh/thành từ ngữ cảnh khi thu hẹp sang phường/xã; hỏi lại tỉnh/thành nếu tên địa phương còn mơ hồ.',
        '- Theo tối đa hai trang danh mục được cho phép đến tin riêng; không lấy ảnh bìa danh mục làm ảnh căn.',
        '- Cho phép một lượt tìm ứng viên ở tỉnh/thành cha khi nguồn chi tiết rỗng; vẫn đối chiếu toàn bộ phường/xã được yêu cầu trước khi trả tin.',
        '- Loại tin chỉ bán đất khi yêu cầu tìm nhà. Đưa trần giá và số phòng vào truy vấn và kiểm tra lại bằng quy tắc.',
        '- API lưu khu vực, các truy vấn đã thử, tiêu chí, lý do loại ứng viên, URL và trích đoạn nguồn. Chi tiết căn có mục “Đối chiếu khu vực và nguồn tin”.',
        '- Tin đúng khu vực có ảnh nhưng chưa có tọa độ xem được trong mục riêng trên map; không gán ghim giả.',
        '',
        '## Kiểm tra giao diện',
        '',
        'Tìm phường Phương Liệt, Hà Nội: truy xuất được một tin Hoàng Văn Thái. Lượt đầu mở được tin từ mục chưa có tọa độ trên map. Lượt cuối thấy một ghim tham chiếu trên đường và thẻ đề xuất; bấm thẻ mới hiện chi tiết. Mở phần đối chiếu thấy đúng yêu cầu, địa chỉ trích nguồn, thời điểm tra cứu, liên kết tin gốc. Tọa độ tham chiếu không xác nhận số nhà. Ở màn hình nhỏ cần thu gọn thanh bên để thao tác phần nội dung.',
        '',
        'Tiện ích đã tải và hiển thị ghim cùng khoảng cách chim bay từ điểm tham chiếu: Đại học Y Hà Nội 895 m, Chợ Ngã Tư Sở 916 m, trung tâm thương mại Artemis 491 m; cùng mầm non, bệnh viện, phòng khám và công viên. Nguồn ngoài tải chậm trong lượt kiểm tra này.',
        '',
        '## Bằng chứng từng tin',
        '',
    ]
    for case in cases:
        for row in case['response'].get('results', []):
            evidence = row['location_evidence']
            quote = evidence['evidence_text'].replace('\n', ' ')[:200]
            lines += [
                f'- **{case["query"]}** — [{row["title"]}]({row["url"]}).',
                f'  Trích đoạn đối chiếu ({evidence["source_field"]}): {quote}',
                '',
            ]
    lines += [
        '## Giới hạn',
        '',
        'Không thể bảo đảm mọi địa bàn luôn có tin bán phù hợp. Kết quả rỗng được ghi là chưa truy xuất được tin đủ chứng cứ, không kết luận không có nhà bán. Đối chiếu dựa trên nội dung tin/thẻ tin/danh mục do nguồn cung cấp, không phải kiểm chứng thực địa hoặc xác nhận ranh giới hành chính chính thức. Không tự suy diễn tên địa bàn sau thay đổi hành chính. Có URL nguồn không đồng nghĩa nguồn đã được sale xác minh.',
        '',
        'Ảnh, pháp lý và giá vẫn cần kiểm tra từ tin gốc; các ghim theo đường chỉ là tham chiếu gần đúng. Các ca ngân sách/phòng ngủ rỗng không được thay bằng tin đắt hơn hoặc ở địa bàn khác.',
        '',
        'Dữ liệu đầy đủ: [bản ghi và kiểm tra](location-audit-2026-12-14.json), [lượt đầu](location-live-initial-2026-12-14.json), [lượt sau sửa](location-live-verified-2026-12-14.json), [thử lại](location-live-recheck-2026-12-14.json).',
    ]
    (folder / 'location-search-2026-12-14.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(json.dumps({'cases': len(cases), 'positive': positive, 'returned': returned, 'audit_issues': issues}))
