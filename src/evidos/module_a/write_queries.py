"""
write_queries.py — [A2.5 ①] 구성안의 Part마다 PubMed 검색식을 만든다 (ADR-0006)

  TopicFrame + OptionSet {options: Option ×1~3}
    │  분석은 칸마다 한 줄(A2와 같은 방식), 구성안은 "구성안 n / Part n: 제목 — 역할"로 풀어
    │  prompts/a25_write_queries.md의 {topic_frame}·{options}에 끼움
    ▼
  llm.ask_structured(지시문, SearchPlan)
    ▼  구성안 수가 OptionSet과 같은지 확인 (스키마는 OptionSet을 모르므로 여기서)
  SearchPlan {options: OptionQueries ×(구성안 수)}
              OptionQueries = {queries: [Part1, Part2, Part3]}

다음 단계: Part마다 pubmed_client.search·fetch → 일치 판정 → grade_evidence.grade_part
근거: 가이드라인 3항(탐색 검색), ADR-0006(LLM은 검색식만, 등급은 코드)
"""

from pathlib import Path

from evidos import llm
from evidos.module_a.build_options import _describe as describe_frame
from evidos.schemas import OptionSet, SearchPlan, TopicFrame

PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "a25_write_queries.md"


def _describe_options(option_set: OptionSet) -> str:
    """OptionSet → 지시서에 넣을 글. 검색식에 필요한 이름·전개·Part 제목·역할만 넣는다."""
    lines = []
    for n, option in enumerate(option_set.options, start=1):
        lines.append(f"구성안 {n}: {option.name} ({option.flow})")
        for m, part in enumerate(option.parts, start=1):  # 예) - Part 1: 제목 — 역할
            lines.append(f"- Part {m}: {part.title} — {part.role}")
    return "\n".join(lines)


def write_queries(frame: TopicFrame, option_set: OptionSet) -> SearchPlan:
    """공통 분석과 구성안을 받아 Part별 PubMed 검색식을 만든다.

    Args:
        frame: A1 analyze_topic이 돌려준 공통 분석
        option_set: A2 build_options가 돌려준 구성안 묶음
    Returns:
        SearchPlan. options[i].queries[j] = i+1번째 구성안의 Part j+1 검색식
    Raises:
        llm.LLMOutputError: 구성안 수가 맞지 않을 때, 또는 llm.ask_structured가 낸 경우
        llm.LLMRefusalError: llm.ask_structured의 거절을 그대로 올린다
    """
    prompt = (
        PROMPT_PATH.read_text(encoding="utf-8")
        .replace("{topic_frame}", describe_frame(frame))
        .replace("{options}", _describe_options(option_set))
    )
    plan = llm.ask_structured(prompt, SearchPlan)  # 지시문 str → SearchPlan
    if len(plan.options) != len(option_set.options):
        raise llm.LLMOutputError(
            f"구성안은 {len(option_set.options)}개인데 검색식 묶음은 {len(plan.options)}개"
        )
    return plan
