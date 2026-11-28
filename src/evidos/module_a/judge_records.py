"""
judge_records.py — [A2.5 ②] Part 1개에 대해 탐색 검색 논문을 LLM이 논문마다 판정한다 (ADR-0006)

  TopicFrame + Part {title, role} + list[PubMedRecord] ×≤10
    │  분석은 칸마다 한 줄(A2와 같음), 논문은 "PMID·연도·출판유형 / 제목 / 초록(잘라서)"으로 풀어
    │  prompts/a25_judge_records.md의 {topic_frame}·{part}·{records}에 끼움
    ▼
  llm.ask_structured(지시문, RecordJudgments)
    ▼
  RecordJudgments {judgments: PaperJudgment ×논문 수}
    (목록 밖 PMID·빠진 판정은 grade_evidence가 "일치 아님"으로 처리한다)

다음 단계: grade_evidence.grade_part가 이 판정으로 A/B/C를 계산한다
근거: 가이드라인 3항, ADR-0006(LLM은 판정만, 등급은 코드), K22(초록은 외부 텍스트)
"""

from pathlib import Path

from evidos import llm
from evidos.module_a.build_options import _describe as describe_frame
from evidos.schemas import Part, PubMedRecord, RecordJudgments, TopicFrame

PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "a25_judge_records.md"
MAX_ABSTRACT_CHARS = 2000  # 논문 10편 × 초록 길이 = 호출 비용. 결론 단락까지 대부분 들어가는 길이


def _describe_records(records: list[PubMedRecord]) -> str:
    """논문 목록 → 지시서에 넣을 글. 초록이 없으면 "(초록 없음)"이라고 적는다."""
    blocks = []
    for record in records:
        abstract = record.abstract or "(초록 없음)"
        if len(abstract) > MAX_ABSTRACT_CHARS:
            abstract = abstract[:MAX_ABSTRACT_CHARS] + " …(이하 생략)"
        blocks.append(
            f"PMID {record.pmid} · {record.year or '연도 없음'} · "
            f"{', '.join(record.publication_types) or '출판유형 없음'}\n"
            f"제목: {record.title}\n초록: {abstract}"
        )
    return "\n\n".join(blocks)


def judge_records(frame: TopicFrame, part: Part, records: list[PubMedRecord]) -> RecordJudgments:
    """Part 1개와 상위 논문을 받아 논문마다 일치·사람 대상·종합 근거를 판정한다.

    Args:
        frame: A1의 공통 분석
        part: 판정 기준이 될 Part (제목·역할을 쓴다)
        records: pubmed_client.fetch()의 결과
    Returns:
        RecordJudgments. 논문이 없으면 LLM을 부르지 않고 빈 판정을 돌려준다
    Raises:
        llm.LLMRefusalError, llm.LLMOutputError: llm.ask_structured의 실패를 그대로 올린다
    """
    if not records:
        return RecordJudgments(judgments=[])
    prompt = (
        PROMPT_PATH.read_text(encoding="utf-8")
        .replace("{topic_frame}", describe_frame(frame))
        .replace("{part}", f"제목: {part.title}\n역할: {part.role}")
        .replace("{records}", _describe_records(records))  # 외부 텍스트는 맨 마지막에 끼운다
    )
    return llm.ask_structured(prompt, RecordJudgments)  # 지시문 str → RecordJudgments
