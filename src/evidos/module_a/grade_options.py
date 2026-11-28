"""
grade_options.py — [A2.5] 구성안 전체에 탐색 등급을 매긴다: 검색식 → PubMed → 판정 → 등급 (ADR-0006)

  TopicFrame + OptionSet (구성안 ≤3 × Part 3)
    │ ① write_queries          LLM 1번 → SearchPlan (Part별 검색식)
    │ ② search + fetch         Part마다 차례로. 동시에 하지 않는다 (NCBI 속도 제한, pubmed_client)
    │ ③ judge_records          Part마다 LLM 1번, 최대 9번을 동시에 (Vercel 시간 한도 300초)
    │ ④ grade_part             코드 계산 (LLM 없음)
    ▼
  GradeSet {options: OptionGrades ×(구성안 수)}   OptionGrades = {parts: PartGrade ×3}

  한 Part라도 실패하면 오류를 그대로 올린다. 구성안은 이미 화면에 있으므로 api.py가 안내만 한다

다음 단계: pipeline.py가 OptionSet 다음으로 이 GradeSet을 내보낸다
근거: 가이드라인 3항, ADR-0006
"""

import logging
import time
from concurrent.futures import ThreadPoolExecutor

from evidos import pubmed_client
from evidos.module_a.grade_evidence import grade_part
from evidos.module_a.judge_records import judge_records
from evidos.module_a.write_queries import write_queries
from evidos.schemas import GradeSet, OptionGrades, OptionSet, TopicFrame

logger = logging.getLogger(__name__)

MAX_PARALLEL_JUDGES = 9  # 구성안 3 × Part 3. 판정 1번 12~15초라 차례로 하면 2분이 넘는다


def grade_options(frame: TopicFrame, option_set: OptionSet) -> GradeSet:
    """구성안마다 Part 1·2·3의 탐색 등급을 매긴다.

    Args:
        frame: A1의 공통 분석
        option_set: A2의 구성안 묶음
    Returns:
        GradeSet. options[i].parts[j] = i+1번째 구성안의 Part j+1 등급
    Raises:
        pubmed_client.PubMedError: PubMed 검색·받기가 끝내 실패했을 때
        llm.LLMRefusalError, llm.LLMOutputError: 검색식 작성이나 판정이 실패했을 때
    """
    started = time.monotonic()
    plan = write_queries(frame, option_set)  # → SearchPlan
    logger.info("A2.5 검색식 %.0f초", time.monotonic() - started)

    jobs = []  # Part 순서대로 (Part, SearchResult, list[PubMedRecord])
    for option, queries in zip(option_set.options, plan.options, strict=True):
        for part, query in zip(option.parts, queries.queries, strict=True):
            search = pubmed_client.search(query)
            jobs.append((part, search, pubmed_client.fetch(search.pmids)))
    logger.info("A2.5 PubMed %.0f초", time.monotonic() - started)

    with ThreadPoolExecutor(max_workers=MAX_PARALLEL_JUDGES) as pool:  # 순서는 jobs 그대로 유지
        judgments = list(pool.map(lambda job: judge_records(frame, job[0], job[2]), jobs))
    logger.info("A2.5 판정 %.0f초", time.monotonic() - started)

    grades = [
        grade_part(search, records, judged)
        for (_, search, records), judged in zip(jobs, judgments, strict=True)
    ]
    return GradeSet(  # [PartGrade ×9] → 3개씩 끊어 구성안별로
        options=[OptionGrades(parts=grades[i : i + 3]) for i in range(0, len(grades), 3)]
    )
