"""
test_write_queries.py — [A2.5 ①] 지시서 채우기와 구성안 수 확인 (실제 API 없음)

  TopicFrame + OptionSet ──► write_queries ──► (가짜) llm.ask_structured ──► 보낸 지시서 · 반환값

확인하는 것: 빈칸이 모두 채워지는가 · Part 제목·역할이 들어가는가 · 구성안 수가 다르면 오류 ·
           지시서 파일이 프롬프트 규칙(XML 태그, 중괄호 자리)을 지키는가
"""

import re

import pytest

from evidos.module_a import write_queries as a25
from evidos.schemas import Option, OptionSet, Part, SearchPlan, TopicFrame

FRAME = TopicFrame(
    population="P값",
    exposure="E값",
    comparison="해당 없음",
    outcome="O값",
    core_question="핵심 질문?",
    provisional_message="잠정 메시지",
    audience="독자",
)


def _option_set(count: int) -> OptionSet:
    def option(n: int) -> Option:
        parts = [
            Part(title=f"안{n} 제목{m}", role=f"안{n} 역할{m}", rationale="r", bridge_question="q?")
            for m in (1, 2, 3)
        ]
        return Option(name=f"안{n}", flow="1→2→3", strength="s", parts=parts)

    return OptionSet(
        options=[option(n) for n in range(1, count + 1)],
        recommended=1,
        recommendation_reason="r",
        shortfall_reason=None if count == 3 else "부족",
    )


def _plan(count: int) -> SearchPlan:
    return SearchPlan(options=[{"queries": ["q1", "q2", "q3"]}] * count)


@pytest.fixture
def fake_llm(monkeypatch):
    """llm.ask_structured를 가짜로 바꾼다. count = 돌려줄 구성안 수, sent = 보낸 지시서."""
    state = {"count": 3, "sent": []}

    def fake_ask(prompt, output_type):
        state["sent"].append((prompt, output_type))
        return _plan(state["count"])

    monkeypatch.setattr(a25.llm, "ask_structured", fake_ask)
    return state


def test_frame_and_every_part_are_sent(fake_llm):
    assert a25.write_queries(FRAME, _option_set(3)) == _plan(3)

    prompt, output_type = fake_llm["sent"][0]
    assert output_type is SearchPlan
    assert re.findall(r"\{\w+\}", prompt) == []  # 빈칸이 남지 않음
    assert "P값" in prompt and "O값" in prompt
    assert "- Part 2: 안3 제목2 — 안3 역할2" in prompt


def test_option_count_mismatch_is_an_error(fake_llm):
    fake_llm["count"] = 2
    with pytest.raises(a25.llm.LLMOutputError, match="3개인데"):
        a25.write_queries(FRAME, _option_set(3))


def test_fewer_options_are_fine_when_counts_match(fake_llm):
    fake_llm["count"] = 2
    assert len(a25.write_queries(FRAME, _option_set(2)).options) == 2


def test_prompt_file_follows_prompt_rules():
    # .claude/rules/prompts.md: XML 태그로 구획, 입력 자리는 중괄호 변수
    text = a25.PROMPT_PATH.read_text(encoding="utf-8")
    for tag in ["role", "guideline", "input", "output_rules"]:
        assert f"<{tag}>" in text and f"</{tag}>" in text
    assert text.count("{topic_frame}") == 1 and text.count("{options}") == 1
