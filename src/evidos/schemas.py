"""
schemas.py — 모듈 A의 단계 사이를 오가는 데이터 모양 (단일 출처)

  topic: str
    │ [A1]
    ▼
  TopicFrame        공통 분석: P·E/I·C·O, 핵심 질문, 잠정 메시지, 예상 독자, (통념)
    │ [A2]
    ▼
  OptionSet         구성안 1~3개 + 추천 + (3개 미만이면) 부족 사유
    └─ Option       이름·전개·강점 + Part 3개
         └─ Part    제목·역할·선정 근거·연결 질문·(등급: v1은 None)
    │ [A3] 사람이 1개 선택
    ▼
  Option

  ── 모듈 B: PubMed 검색 (pubmed_client.py가 채운다. LLM 출력 아님) ──
  검색식: str
    │ esearch
    ▼
  SearchResult      검색 기록: 검색식·PubMed 해석·정렬·전체 건수·PMID 목록·검색일
    │ efetch (PMID 목록)
    ▼
  list[PubMedRecord]  논문 1편: PMID·제목·초록·저널·연도·출판유형

  ── A2.5: 등급화 (ADR-0006) ──
  TopicFrame + OptionSet
    │ LLM이 Part마다 검색식 작성
    ▼
  SearchPlan        구성안마다 OptionQueries: Part 1·2·3 검색식 3개
    │ pubmed_client.search / fetch (Part마다)
    ▼
  Part + list[PubMedRecord]
    │ LLM이 논문마다 판정
    ▼
  RecordJudgments   논문별 PaperJudgment: Part 일치·사람 대상·종합 근거·이유
    │ 코드가 가이드라인 3항 표로 계산 (LLM은 등급 글자를 고르지 않는다)
    ▼
  PartGrade         등급·일치 수/분모·조건 4개 충족 여부·미충족 사유·대표 논문·검색 기록
    │ 구성안마다 Part 3개씩 모음
    ▼
  GradeSet          OptionSet과 같은 순서의 OptionGrades ×(구성안 수)

LLM 출력은 llm.py에서 이 모델들로 검사된다. 칸이 비거나 모양이 틀리면 여기서 걸린다.
필드 description은 칸 이름표만 적는다. 작성 규칙은 prompts/*.md에 둔다.
근거: 가이드라인 2항(공통 분석·Part 역할), 5항(출력 항목), ADR-0002(등급 자리)
"""

from datetime import date
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.json_schema import SkipJsonSchema

Grade = Literal["A", "B", "C", "판정 보류"]  # 가이드라인 3항
# "일부" = 동물·세포와 사람 연구가 섞인 리뷰 등. 등급 계산은 "예"와 같고 화면에만 ▲ (사용자 결정)
HumanMatch = Literal["예", "일부", "아니오"]


class _Schema(BaseModel):
    """모든 모델의 공통 규칙: 빈 문자열 금지, 정의되지 않은 칸 금지."""

    model_config = ConfigDict(str_min_length=1, extra="forbid")


class TopicFrame(_Schema):
    """[A1 출력] 주제의 공통 분석. 가이드라인 2항."""

    population: str = Field(description="P: 연구 대상")
    exposure: str = Field(description="E/I: 노출 또는 중재")
    comparison: str = Field(description="C: 비교")
    outcome: str = Field(description="O: 결과")
    core_question: str = Field(description="핵심 질문")
    provisional_message: str = Field(description="잠정 메시지")
    audience: str = Field(description="예상 독자")
    common_belief: str | None = Field(default=None, description="통념")


class Part(_Schema):
    """구성안의 Part 1개. 몇 번째 Part인지는 Option.parts 안의 위치로 정한다."""

    title: str = Field(description="Part 제목")
    role: str = Field(description="역할과 범위")
    rationale: str = Field(description="선정 근거")
    bridge_question: str = Field(description="연결 질문")
    # LLM에게 보내는 스키마에서 빼서, LLM이 등급을 지어낼 수 없게 한다 (ADR-0002, 가이드라인 3항)
    grade: SkipJsonSchema[Grade | None] = None


class Option(_Schema):
    """[A3에서 고르는 단위] 구성안 1개. 가이드라인 5항."""

    name: str = Field(description="구성안 이름")  # 예) "남녀 비교형"
    flow: str = Field(description="전개")  # 예) "남성 → 여성 → 통합 관리"
    strength: str = Field(description="이 안의 강점")
    parts: list[Part] = Field(min_length=3, max_length=3)  # [Part 1, Part 2, Part 3]


class OptionSet(_Schema):
    """[A2 출력] 구성안 묶음과 추천. 가이드라인 4·5항."""

    options: list[Option] = Field(min_length=1, max_length=3)
    recommended: int = Field(ge=1, description="우선 추천하는 구성안 번호")  # 1부터 센다
    recommendation_reason: str = Field(description="추천 이유와 구성안 간 차이")
    shortfall_reason: str | None = Field(default=None, description="구성안이 3개 미만인 이유")

    @model_validator(mode="after")
    def _check_consistency(self) -> Self:
        if self.recommended > len(self.options):
            raise ValueError(f"recommended={self.recommended}인데 구성안은 {len(self.options)}개다")
        # 억지로 3개를 채우지 않되, 부족하면 이유를 남긴다 (가이드라인 5항)
        if len(self.options) < 3 and self.shortfall_reason is None:
            raise ValueError("구성안이 3개 미만이면 shortfall_reason이 필요하다")
        return self


# ── 모듈 B: PubMed 검색 결과 ────────────────────────────────────────────────


class SearchResult(_Schema):
    """[esearch 출력] 검색 1번의 기록. 가이드라인 3항 Q1′ 기록 항목."""

    term: str = Field(description="보낸 검색식")
    query_translation: str | None = Field(default=None, description="PubMed가 해석한 검색식")
    sort: Literal["relevance", "pub_date"] = Field(description="정렬")
    count: int = Field(ge=0, description="전체 일치 건수")  # pmids 개수가 아니라 PubMed 전체
    pmids: list[str] = Field(description="상위 PMID 목록")  # 예) ["40587168", "38892706"]
    searched_on: date = Field(description="검색일")


class PubMedRecord(_Schema):
    """[efetch 출력] 논문 1편. 초록·연도가 없는 논문도 있다."""

    pmid: str = Field(description="PMID")
    title: str = Field(description="제목")
    # 초록이 없으면 적합성을 확인할 수 없으므로 일치로 세지 않는다 (가이드라인 3항)
    abstract: str | None = Field(default=None, description="초록")
    journal: str = Field(description="저널")
    year: int | None = Field(default=None, description="출판 연도")  # 최근 10년 점검용
    # 예) ["Review", "Systematic Review"]. 논평·서신·철회 논문 걸러내기에 쓴다 (가이드라인 3항)
    publication_types: list[str] = Field(description="출판유형")


# ── A2.5: 등급화 (ADR-0006) ─────────────────────────────────────────────────


class OptionQueries(_Schema):
    """구성안 1개의 Part별 PubMed 검색식. 몇 번째 안인지는 SearchPlan.options의 위치로 정한다."""

    # [Part 1, Part 2, Part 3]. 예) "(vitamin D) AND (fracture) AND (aged) AND (mechanism)"
    queries: list[str] = Field(min_length=3, max_length=3, description="Part 1·2·3 PubMed 검색식")


class SearchPlan(_Schema):
    """[LLM 출력] 구성안마다 Part별 검색식. 구성안 수는 OptionSet과 같아야 한다(코드가 확인)."""

    options: list[OptionQueries] = Field(min_length=1, max_length=3)


class PaperJudgment(_Schema):
    """[LLM 출력의 1칸] 논문 1편이 Part를 뒷받침하는지. 가이드라인 3항."""

    pmid: str = Field(description="PMID")
    # 초록 등으로 적합성을 확인할 수 없으면 False (가이드라인 3항)
    matches_part: bool = Field(description="Part의 역할·P·E/I·O와 일치")
    human_population: HumanMatch = Field(description="P와 맞는 사람 대상 연구")
    is_synthesis: bool = Field(
        description="적합한 종합 근거 (체계적 문헌고찰·메타분석·리뷰·가이드라인)"
    )
    reason: str = Field(description="판정 이유")


class RecordJudgments(_Schema):
    """[LLM 출력] Part 1개에 대한 상위 논문 판정 목록."""

    judgments: list[PaperJudgment]


class EvidencePaper(_Schema):
    """[코드 출력의 1칸] 일치로 센 논문 1편. 화면의 대표 논문 목록에 쓴다."""

    pmid: str
    title: str
    year: int | None
    human_population: HumanMatch  # "일부"면 화면에 ▲
    is_synthesis: bool
    reason: str  # LLM의 판정 이유


class PartGrade(_Schema):
    """[코드 출력] Part 1개의 탐색 등급과 그 근거. LLM이 채우지 않는다."""

    grade: Grade
    matched: int = Field(ge=0)  # 일치로 센 논문 수
    checked: int = Field(ge=0)  # 분모: 실제로 확인한 상위 논문 수 (가이드라인 3항)
    has_synthesis: bool  # 일치 논문 중 적합한 종합 근거 ≥1편
    has_recent: bool  # 일치 논문 중 최근 10년 내 ≥1편
    has_human: bool  # 일치 논문 중 P와 맞는 사람 연구 ≥1편
    unmet: list[str]  # 못 채운 조건. 예) ["일치 5/10 미만", "종합 근거 없음"]
    representative: list[EvidencePaper]  # 일치 논문, 관련도순 (가이드라인 3항 기록 항목: 대표 PMID)
    search: SearchResult  # 이 등급을 낸 검색 기록


class OptionGrades(_Schema):
    """구성안 1개의 Part 1·2·3 등급. 몇 번째 안인지는 GradeSet.options의 위치로 정한다."""

    parts: list[PartGrade] = Field(min_length=3, max_length=3)


class GradeSet(_Schema):
    """[A2.5 출력] OptionSet과 같은 순서로, 구성안마다 Part 등급. 화면이 구성안 카드에 붙인다."""

    options: list[OptionGrades] = Field(min_length=1, max_length=3)
