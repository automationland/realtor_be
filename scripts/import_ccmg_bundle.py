"""Validate or idempotently import the CCMG bundle into PostgreSQL and Qdrant.

Dry-run is the default. Existing tables and collections are never dropped or
recreated; records are upserted by stable source IDs into dedicated CCMG stores.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
import zipfile
from collections import defaultdict
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


SNAPSHOT = '2026-11-24'
LABELS = 'ABCDEFGH'


def normalize(value: str) -> str:
    decomposed = unicodedata.normalize('NFD', value.casefold())
    plain = ''.join(char for char in decomposed if unicodedata.category(char) != 'Mn')
    plain = plain.replace('đ', 'd')
    return ' '.join(re.sub(r'[^a-z0-9]+', ' ', plain).split())


def parse_options(raw: object) -> list[dict[str, str]]:
    if isinstance(raw, list):
        parts = [str(value).strip() for value in raw]
    else:
        parts = [part.strip() for part in str(raw or '').split('|') if part.strip()]
    options: list[dict[str, str]] = []
    for part in parts:
        match = re.match(r'^\s*([A-H])\s*[.)\-:]\s*(.*?)\s*$', part, flags=re.IGNORECASE)
        if match:
            label, text = match.group(1).upper(), match.group(2).strip()
        else:
            label, text = LABELS[len(options)], part
        if text:
            options.append({'label': label, 'text': text})
    return options


def resolve_answer(raw: str, options: list[dict[str, str]]) -> tuple[str | None, str]:
    answer = str(raw or '').strip()
    label_match = re.match(r'^\s*([A-H])\s*[.)\-:]?\s*(.*?)\s*$', answer, flags=re.IGNORECASE)
    if label_match:
        label = label_match.group(1).upper()
        suffix = label_match.group(2).strip()
        candidate = next((item for item in options if item['label'] == label), None)
        if candidate and (not suffix or normalize(candidate['text']) == normalize(suffix)):
            return label, candidate['text']
    match = next((item for item in options if normalize(item['text']) == normalize(answer)), None)
    return (match['label'], match['text']) if match else (None, answer)


def _find_one(names: list[str], suffix: str) -> str:
    matches = [name for name in names if name.endswith(suffix)]
    if len(matches) != 1:
        raise ValueError(f'Expected exactly one {suffix}; found {len(matches)}')
    return matches[0]


def read_bundle(bundle: Path) -> tuple[list[dict], list[dict], dict]:
    with zipfile.ZipFile(bundle) as archive:
        bad_file = archive.testzip()
        if bad_file:
            raise ValueError(f'ZIP CRC failed at {bad_file}')
        names = archive.namelist()
        qa_path = _find_one(names, '02_qa_exam_dataset/all_standardized_qa.json')
        source_rows = json.loads(archive.read(qa_path))
        raw_questions = []
        groups: dict[str, list[dict]] = defaultdict(list)
        for source in source_rows:
            question = str(source.get('Question') or '').strip()
            options = parse_options(source.get('Options'))
            label, correct_text = resolve_answer(str(source.get('Correct Answer') or ''), options)
            group_key = normalize(question)
            if not group_key:
                raise ValueError(f"Empty question in source record {source.get('ID')}")
            item = {
                'id': str(source.get('ID') or '').strip(),
                'dataset_code': str(source.get('ID') or '').split('_', 1)[0],
                'question': question,
                'options': options,
                'correct_label': label,
                'correct_answer': correct_text,
                'topic_raw': str(source.get('Topic') or '').strip() or None,
                'explanation': str(source.get('Explanation') or '').strip() or None,
                'term': str(source.get('Term') or '').strip() or None,
                'term_content': str(source.get('Term Content') or '').strip() or None,
                'reference': str(source.get('Reference') or '').strip() or None,
                'duplicate_group': hashlib.sha256(group_key.encode('utf-8')).hexdigest(),
                'source_file': qa_path,
                'source_snapshot': SNAPSHOT,
                '_answer_norm': normalize(correct_text),
            }
            if not item['id'] or not options:
                raise ValueError(f"Missing id/options in record {source.get('ID')}")
            groups[group_key].append(item)
            raw_questions.append(item)

        active_ids: set[str] = set()
        conflicting_groups = 0
        unresolved = 0
        for duplicates in groups.values():
            answer_values = {row['_answer_norm'] for row in duplicates}
            resolvable = all(row['correct_label'] for row in duplicates)
            if not resolvable:
                unresolved += len(duplicates)
            if len(answer_values) != 1 or not resolvable:
                conflicting_groups += 1
                for row in duplicates:
                    row['quality_flags'] = ['duplicate_answer_conflict' if len(answer_values) > 1 else 'answer_unresolved']
                continue
            canonical = min(duplicates, key=lambda row: row['id'])
            canonical['quality_flags'] = []
            active_ids.add(canonical['id'])
            for row in duplicates:
                if row is not canonical:
                    row['quality_flags'] = ['duplicate_prompt']

        for row in raw_questions:
            row['is_active'] = row['id'] in active_ids
            row.pop('_answer_norm', None)

        law_rows = []
        seen_law_ids: dict[str, int] = defaultdict(int)
        duplicate_law_ids = 0
        law_paths = sorted(
            name for name in names if '01_law_documents/chunks_19_laws/' in name and name.endswith('.json')
        )
        for path in law_paths:
            chunks = json.loads(archive.read(path))
            if not isinstance(chunks, list):
                raise ValueError(f'Law chunk file must contain a JSON array: {path}')
            for chunk in chunks:
                metadata = chunk.get('metadata') or {}
                chunk_id = str(chunk.get('id') or '').strip()
                content = str(chunk.get('content') or '').strip()
                if not chunk_id or not content:
                    raise ValueError(f'Law chunk is missing id/content: {path}')
                seen_law_ids[chunk_id] += 1
                ordinal = seen_law_ids[chunk_id]
                if ordinal > 1:
                    duplicate_law_ids += 1
                stored_id = chunk_id if ordinal == 1 else f'{chunk_id}__duplicate_{ordinal}'
                metadata_copy = dict(metadata)
                metadata_copy['source_chunk_id'] = chunk_id
                metadata_copy['source_duplicate_ordinal'] = ordinal
                law_rows.append({
                    'id': stored_id,
                    'content': content,
                    'law_id': metadata.get('law_id'),
                    'law_no': metadata.get('law_no'),
                    'law_title': metadata.get('law_title'),
                    'effective_date': metadata.get('effective_date'),
                    'expiry_date': metadata.get('expiry_date'),
                    'article_no': metadata.get('article_no'),
                    'exact_citation': metadata.get('exact_citation'),
                    'chunk_type': metadata.get('chunk_type'),
                    'metadata_json': metadata_copy,
                    'source_file': path,
                    'source_snapshot': SNAPSHOT,
                })
        report = {
            'bundle': str(bundle),
            'bundle_sha256': hashlib.sha256(bundle.read_bytes()).hexdigest(),
            'snapshot_date': SNAPSHOT,
            'canonical_questions': len(raw_questions),
            'active_quiz_questions': len(active_ids),
            'question_duplicate_groups': len(groups),
            'question_groups_excluded_for_conflict_or_unresolved_answer': conflicting_groups,
            'unresolved_answer_rows': unresolved,
            'legal_chunk_files': len(law_paths),
            'legal_chunks': len(law_rows),
            'duplicate_source_law_chunk_ids_preserved_with_stable_suffix': duplicate_law_ids,
            'non_exam_groups_preserved_outside_import': [
                '03_land_prices', '04_province_mapping_63_to_34', '05_reference_constants_and_eval'
            ],
        }
        return raw_questions, law_rows, report


def _upsert_rows(session, model, rows: list[dict], chunk_size: int = 300) -> None:
    from sqlalchemy.dialects.postgresql import insert

    for offset in range(0, len(rows), chunk_size):
        batch = rows[offset:offset + chunk_size]
        statement = insert(model).values(batch)
        mutable = {key: getattr(statement.excluded, key) for key in batch[0] if key != 'id'}
        session.execute(statement.on_conflict_do_update(index_elements=['id'], set_=mutable))
    session.commit()


def _ensure_collection(client, name: str, dimension: int) -> None:
    from qdrant_client import models

    if not client.collection_exists(name):
        client.create_collection(
            collection_name=name,
            vectors_config=models.VectorParams(size=dimension, distance=models.Distance.COSINE),
        )
    details = client.get_collection(name)
    vectors = details.config.params.vectors
    if isinstance(vectors, dict) or vectors.size != dimension or vectors.distance != models.Distance.COSINE:
        raise ValueError(f'Existing collection {name} has incompatible vector configuration; left untouched.')


def _index_vectors(
    client, collection: str, embedder, rows: list[dict], text_for, payload_for,
    payload_id_field: str, batch_size: int = 64,
) -> None:
    from qdrant_client import models

    existing: set[str] = set()
    offset = None
    while True:
        points, offset = client.scroll(
            collection_name=collection,
            limit=512,
            offset=offset,
            with_payload=[payload_id_field],
            with_vectors=False,
        )
        existing.update(
            str(point.payload[payload_id_field])
            for point in points
            if point.payload and point.payload.get(payload_id_field) is not None
        )
        if offset is None:
            break
    pending = [row for row in rows if str(row['id']) not in existing]
    if not pending:
        print(f'Already indexed {len(rows)} points in {collection}; skipped.', flush=True)
        return
    print(f'Embedding {len(pending)} missing of {len(rows)} points in {collection}.', flush=True)
    offset = 0
    while offset < len(pending):
        window = pending[offset:offset + batch_size]
        max_tokens = max((row.get('_embedding_token_length', 256) for row in window), default=256)
        safe_size = max(1, min(batch_size, 4096 // max(1, max_tokens)))
        batch = pending[offset:offset + safe_size]
        original_model_batch_size = embedder.batch_size
        embedder.batch_size = min(original_model_batch_size or safe_size, safe_size)
        try:
            vectors = embedder.encode([text_for(row) for row in batch])
        finally:
            embedder.batch_size = original_model_batch_size
        client.upsert(
            collection_name=collection,
            points=[
                models.PointStruct(
                    id=str(uuid5(NAMESPACE_URL, f"realtor-learning:{collection}:{row['id']}")),
                    vector=vector,
                    payload=payload_for(row),
                )
                for row, vector in zip(batch, vectors, strict=True)
            ],
            wait=True,
        )
        print(f'Indexed {min(offset + len(batch), len(pending))}/{len(pending)} pending in {collection}', flush=True)
        offset += len(batch)


def _split_law_chunks_for_embedding(rows: list[dict], embedder) -> list[dict]:
    """Split only oversized embedding texts while keeping full source text in PostgreSQL."""
    tokenizer = next(
        module.tokenizer
        for module in embedder.model._modules.values()
        if getattr(module, 'tokenizer', None) is not None
    )
    limit = embedder.max_sequence_length
    content_limit = max(8, limit - 2)
    output: list[dict] = []
    for row in rows:
        token_ids = tokenizer.encode(row['content'], add_special_tokens=False)
        if len(token_ids) <= content_limit:
            output.append({**row, '_embedding_token_length': len(token_ids)})
            continue
        segments = [
            tokenizer.decode(token_ids[start:start + content_limit], skip_special_tokens=True).strip()
            for start in range(0, len(token_ids), content_limit)
        ]
        segments = [segment for segment in segments if segment]
        for index, segment in enumerate(segments, start=1):
            output.append({
                **row,
                'id': f"{row['id']}::part-{index}",
                'content': segment,
                'parent_id': row['id'],
                'chunk_part': index,
                'chunk_part_count': len(segments),
                '_embedding_token_length': min(content_limit, len(token_ids) - (index - 1) * content_limit),
            })
    # Length grouping minimizes tokenizer padding in each inference batch.
    return sorted(output, key=lambda row: row['_embedding_token_length'])


def apply_postgres(questions: list[dict], laws: list[dict]) -> None:
    from app.infrastructure.db.models import LearningLawChunkRow, LearningQuestionRow
    from app.infrastructure.db.session import new_session

    with new_session() as session:
        _upsert_rows(session, LearningQuestionRow, questions)
        _upsert_rows(session, LearningLawChunkRow, laws)


def apply_import(questions: list[dict], laws: list[dict]) -> None:
    from qdrant_client import QdrantClient

    from app.infrastructure.config import get_settings
    from app.infrastructure.embeddings.sentence_transformer import SentenceTransformerEmbedder

    settings = get_settings()
    embedder = SentenceTransformerEmbedder(batch_size=max(64, settings.embedding_batch_size))
    client = QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key or None, timeout=30)
    _ensure_collection(client, settings.qdrant_learning_questions_collection, embedder.dimension)
    _ensure_collection(client, settings.qdrant_learning_laws_collection, embedder.dimension)

    apply_postgres(questions, laws)

    _index_vectors(
        client,
        settings.qdrant_learning_questions_collection,
        embedder,
        questions,
        lambda row: row['question'] + '\n' + '\n'.join(f"{item['label']}. {item['text']}" for item in row['options']),
        lambda row: {
            'question_id': row['id'], 'dataset_code': row['dataset_code'],
            'topic_raw': row['topic_raw'], 'question': row['question'],
            'is_active': row['is_active'], 'source_snapshot': SNAPSHOT,
        },
        payload_id_field='question_id',
    )
    indexed_laws = _split_law_chunks_for_embedding(laws, embedder)
    _index_vectors(
        client,
        settings.qdrant_learning_laws_collection,
        embedder,
        indexed_laws,
        lambda row: row['content'],
        lambda row: {
            'chunk_id': row.get('parent_id', row['id']), 'segment_id': row['id'],
            'chunk_part': row.get('chunk_part', 1), 'chunk_part_count': row.get('chunk_part_count', 1),
            'law_id': row['law_id'], 'law_no': row['law_no'],
            'law_title': row['law_title'], 'effective_date': row['effective_date'],
            'expiry_date': row['expiry_date'], 'article_no': row['article_no'],
            'exact_citation': row['exact_citation'], 'content': row['content'],
            'source_snapshot': SNAPSHOT,
        },
        payload_id_field='segment_id',
    )
    client.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', required=True, type=Path, help='Path to ccmg_data_bundle.zip')
    parser.add_argument('--apply', action='store_true', help='Write to the new CCMG tables and collections')
    parser.add_argument('--db-only', action='store_true', help='Upsert the canonical data into PostgreSQL without embedding')
    args = parser.parse_args()
    if args.apply and args.db_only:
        parser.error('Choose either --apply or --db-only')
    if not args.bundle.is_file():
        parser.error(f'Bundle not found: {args.bundle}')
    questions, laws, report = read_bundle(args.bundle)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not args.apply:
        if args.db_only:
            apply_postgres(questions, laws)
            print('PostgreSQL data import completed. Qdrant vector indexing is still pending.')
            return 0
        print('Dry-run only. Run Alembic upgrade first, then pass --apply to ingest.')
        return 0
    apply_import(questions, laws)
    print('CCMG import completed. Existing collections and housing data were not modified.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
