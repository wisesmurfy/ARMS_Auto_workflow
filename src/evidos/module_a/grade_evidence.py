"""
grade_evidence.py — [A2.5] Part 1개의 탐색 검색 결과를 A/B/C 등급으로 바꾼다 (LLM 없음, ADR-0006)

  SearchResult {pmids ×10, searched_on}  +  list[PubMedRecord]  +  RecordJudgments (LLM 판정)
    │  ① 상위 10건만, PMID로 판정과 논문을 맞춘다 (목록에 없는 PMID의 판정은 버린다)
    │  ② 논평·서신·철회 등은 일치로 세지 않는다. 분모에는 남긴다
    │  ③ 조건 4개: 일치 ≥5 · 종합 근거 · 최근 10년 · 사람 연구
    ▼
  PartGrade {grade, matched/checked, has_*, unmet, representative: EvidencePaper ×일치 수, search}

  등급 (가이드라인 3항 표)
    판정 보류  확인한 논문이 10건 미만
    C         일치 ≤2, 또는 사람 연구 없음(대상 불일치·동물·세포뿐), 또는 조건 2개 이상 미충족
    A         조건 4개 모두 충족
    B         A도 C도 아님

  A/B/C는 문헌 확보 가능성 등급이다. GRADE의 근거 확실성이 아니다 (가이드라인 3항)
"""

from evidos.schemas import (
    EvidencePaper,
    Grade,
    PartGrade,
    PubMedRecord,
    RecordJudgments,
    SearchResult,
)

TOP_N = 10  # 가이드라인 3항: 상위 10건 확인
MIN_MATCH_FOR_A = 5
MAX_MATCH_FOR_C = 2
RECENT_YEARS = 10  # 검색 연도 포함 10개 연도. 예) 2026년 검색 → 2017~2026

# 지지 근거로 세지 않는 PubMed 출판유형 (가이드라인 3항: 논평·서신·프로토콜·철회)
NON_SUPPORTING_TYPES = frozenset(
    {
        "Comment",
        "Letter",
        "Editorial",
        "Retracted Publication",
        "Retraction of Publication",
        "Expression of Concern",
        "Published Erratum",
        "Clinical Trial Protocol",
    }
)


def grade_part(
    search: SearchResult, records: list[PubMedRecord], judgments: RecordJudgments
) -> PartGrade:
    """탐색 검색 1번의 결과로 Part 등급을 계산한다.

    Args:
        search: pubmed_client.search()의 결과. pmids 순서가 관련도순
        records: pubmed_client.fetch()의 결과. 칸이 빠져 제외된 논문은 없을 수 있다
        judgments: LLM이 논문마다 판정한 결과
    Returns:
        PartGrade. 판정·논문이 없는 PMID는 "확인 불가"로 보아 일치로 세지 않는다
    """
    top = search.pmids[:TOP_N]
    record_of = {r.pmid: r for r in records}  # list → {pmid: PubMedRecord}
    judgment_of = {j.pmid: j for j in judgments.judgments}  # 목록 밖 PMID는 아래에서 안 쓰인다

    matched = [
        (record_of[pmid], judgment_of[pmid])
        for pmid in top
        if pmid in record_of
        and pmid in judgment_of
        and judgment_of[pmid].matches_part
        and not NON_SUPPORTING_TYPES.intersection(record_of[pmid].publication_types)
    ]
    first_recent_year = search.searched_on.year - RECENT_YEARS + 1
    has_synthesis = any(j.is_synthesis for _, j in matched)
    has_recent = any(r.year is not None and r.year >= first_recent_year for r, _ in matched)
    has_human = any(j.human_population != "아니오" for _, j in matched)  # "일부"도 사람 연구로 셈

    checked = len(top)
    unmet = [
        message
        for failed, message in [
            (len(matched) < MIN_MATCH_FOR_A, f"일치 {len(matched)}/{checked} (5건 미만)"),
            (not has_synthesis, "적합한 종합 근거 없음"),
            (not has_recent, f"최근 10년({first_recent_year}~) 연구 없음"),
            (not has_human, "P와 맞는 사람 연구 없음"),
        ]
        if failed
    ]
    return PartGrade(
        grade=_grade(checked, len(matched), has_human, unmet),
        matched=len(matched),
        checked=checked,
        has_synthesis=has_synthesis,
        has_recent=has_recent,
        has_human=has_human,
        unmet=unmet,
        representative=[
            EvidencePaper(
                pmid=r.pmid,
                title=r.title,
                year=r.year,
                human_population=j.human_population,
                is_synthesis=j.is_synthesis,
                reason=j.reason,
            )
            for r, j in matched
        ],
        search=search,
    )


def _grade(checked: int, matched: int, has_human: bool, unmet: list[str]) -> Grade:
    """가이드라인 3항 표. 보류 → C → A → B 순서로 본다."""
    if checked < TOP_N:
        return "판정 보류"
    if matched <= MAX_MATCH_FOR_C or not has_human or len(unmet) >= 2:
        return "C"
    if not unmet:
        return "A"
    return "B"
