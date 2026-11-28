"""
test_grade_evidence.py — [A2.5] 등급 계산이 가이드라인 3항 표와 같은지 확인한다 (LLM·인터넷 없음)

  가짜 SearchResult(PMID 0~9) + PubMedRecord ×10 + 판정 ×10 ──► grade_part ──► 등급 · 일치 수 · 사유

확인하는 것: A · B · C 세 가지 길 · 판정 보류 · 서신 제외 · 지어낸 PMID 무시 · 최근 10년 경계
"""

from datetime import date

from evidos.module_a.grade_evidence import grade_part
from evidos.schemas import PaperJudgment, PubMedRecord, RecordJudgments, SearchResult

PMIDS = [str(i) for i in range(10)]


def _search(pmids: list[str] = PMIDS) -> SearchResult:
    return SearchResult(
        term="t", sort="relevance", count=100, pmids=pmids, searched_on=date(2026, 11, 28)
    )


def _record(pmid: str, year: int = 2020, types: tuple[str, ...] = ("Journal Article",)):
    return PubMedRecord(pmid=pmid, title="t", journal="j", year=year, publication_types=list(types))


def _judge(pmid: str, match: bool = True, human: str = "예", synthesis: bool = False):
    return PaperJudgment(
        pmid=pmid, matches_part=match, human_population=human, is_synthesis=synthesis, reason="r"
    )


def _grade(judgments: list[PaperJudgment], records=None, search=None):
    records = records if records is not None else [_record(p) for p in PMIDS]
    return grade_part(search or _search(), records, RecordJudgments(judgments=judgments))


def test_grade_a_when_all_four_conditions_met():
    result = _grade([_judge(p, match=int(p) < 6, synthesis=p == "0") for p in PMIDS])
    assert (result.grade, result.matched, result.checked, result.unmet) == ("A", 6, 10, [])
    assert [p.pmid for p in result.representative] == ["0", "1", "2", "3", "4", "5"]
    assert result.representative[0].is_synthesis and result.representative[0].reason == "r"


def test_grade_b_when_one_condition_missing():
    result = _grade([_judge(p, match=int(p) < 6) for p in PMIDS])  # 종합 근거 없음
    assert result.grade == "B"
    assert result.unmet == ["적합한 종합 근거 없음"]


def test_grade_c_when_two_or_fewer_match():
    result = _grade([_judge(p, match=int(p) < 2, synthesis=True) for p in PMIDS])
    assert (result.grade, result.matched) == ("C", 2)


def test_grade_c_when_no_human_study():
    result = _grade([_judge(p, human="아니오", synthesis=True) for p in PMIDS])  # 동물 연구뿐
    assert result.grade == "C"
    assert result.unmet == ["P와 맞는 사람 연구 없음"]


def test_grade_c_when_two_conditions_missing():
    result = _grade([_judge(p, match=int(p) < 4) for p in PMIDS])  # 일치 4 + 종합 근거 없음
    assert result.grade == "C"
    assert len(result.unmet) == 2


def test_pending_when_fewer_than_ten_results():
    pmids = PMIDS[:7]
    result = _grade(
        [_judge(p, synthesis=True) for p in pmids], [_record(p) for p in pmids], _search(pmids)
    )
    assert (result.grade, result.checked) == ("판정 보류", 7)  # 분모는 실제로 확인한 수


def test_letters_stay_in_denominator_but_do_not_match():
    records = [_record(p, types=("Letter",)) if int(p) < 8 else _record(p) for p in PMIDS]
    result = _grade([_judge(p, synthesis=True) for p in PMIDS], records)
    assert (result.matched, result.checked, result.grade) == (2, 10, "C")


def test_judgment_for_unknown_pmid_is_ignored():
    result = _grade([_judge("999", synthesis=True)] * 6)  # LLM이 지어낸 PMID
    assert (result.matched, result.grade) == (0, "C")


def test_recent_window_includes_search_year_minus_nine():
    judgments = [_judge(p, synthesis=True) for p in PMIDS]
    assert _grade(judgments, [_record(p, year=2017) for p in PMIDS]).grade == "A"
    old = _grade(judgments, [_record(p, year=2016) for p in PMIDS])
    assert (old.grade, old.has_recent) == ("B", False)


def test_partly_human_review_counts_as_human():
    judgments = [_judge(p, human="아니오", synthesis=True) for p in PMIDS]
    judgments[0] = _judge("0", human="일부", synthesis=True)  # 동물·사람이 섞인 리뷰 1편
    result = _grade(judgments)
    assert (result.has_human, result.grade) == (True, "A")
