# 파이썬 문법 사전

리뷰 카드 8번에서 처음 나온 문법을 모은다. 두 번째부터는 "사전 #n"으로만 가리킨다.

| # | 문법 | 한 줄 뜻 | 처음 본 곳 | 다시 본 횟수 |
|---|------|---------|-----------|------------|
| 1 | `class 이름(BaseModel):` + `칸: 타입` | 데이터 모양(양식지) 정의. 칸마다 타입을 적으면 Pydantic이 값이 맞는지 검사한다 | schemas.py:36 | 0 |
| 2 | `str \| None` | "글자 또는 비어 있음". 없어도 되는 칸에 쓴다 | schemas.py:46 | 0 |
| 3 | `try:` … `except 오류종류:` | 실패할 수 있는 일을 시도하고, 그 오류가 나면 멈추지 않고 except 아래를 실행한다 | llm.py:89 | 0 |
| 4 | `def f[T: BaseModel](x: type[T]) -> T` | "넣은 모양 그대로 돌려준다"는 표시. TopicFrame을 넣으면 TopicFrame이 나온다 | llm.py:52 | 0 |
| 5 | `@pytest.fixture` (함수 위 `@이름`) | 아래 함수에 기능을 덧씌운다. fixture는 "테스트가 인자 이름으로 달라고 하면 pytest가 준비해 넘겨주는 도구" | tests/test_llm.py:60 | 0 |
| 6 | `def f(**request):` | 이름 붙은 인자(`model=...`, `max_tokens=...`)를 몽땅 사전(dict) 하나로 받는다 | tests/test_llm.py:55 | 0 |
| 7 | `Path(__file__).parent / "prompts"` | 파일 경로 다루기. `__file__`은 지금 파일 위치, `.parent`는 한 단계 위 폴더, `/`는 경로 잇기 | module_a/analyze_topic.py:21 | 0 |
| 8 | `raise 오류종류("메시지")` | 일부러 오류를 내서 실행을 멈추고 부른 쪽에 알린다 (#3 `except`로 받을 수 있다) | module_a/analyze_topic.py:38 | 0 |
| 9 | `f"- {이름}: {값}"` | f-문자열. 따옴표 앞 `f`가 있으면 `{ }` 안의 변수 값이 글자 속에 채워진다 | module_a/build_options.py:30 | 0 |
| 10 | `for 키, 값 in 사전.items():` | 사전(dict)의 (이름, 내용) 쌍을 하나씩 꺼내 두 변수에 나눠 담으며 반복한다 | module_a/build_options.py:27 | 0 |
| 11 | `yield 값` | 함수가 끝나기 전에 값을 하나 "먼저 내보내고" 잠깐 멈춘다. 다음 값을 달라고 하면 그 자리부터 이어서 실행한다 | pipeline.py:40 | 0 |
| 12 | `from datetime import date` / `칸: date` | 날짜(연-월-일) 타입. Pydantic이 "2026-11-28" 같은 글자를 진짜 날짜로 바꿔 줘서 날짜 계산을 할 수 있다 | schemas.py:108 | 0 |
| 13 | `[식 for x in 목록]` | 리스트 컴프리헨션. 목록의 항목마다 식을 적용해 새 목록을 한 줄로 만든다 | pubmed_parse.py:67 | 0 |
| 14 | `A if 조건 else B` | 조건이 참이면 A, 거짓이면 B를 값으로 쓴다 (한 줄짜리 if) | pubmed_parse.py:46 | 0 |
| 15 | `global 이름` | 함수 안에서 파일 맨 위 변수를 바꾸겠다는 선언. 없으면 함수 안에 같은 이름의 새 변수가 생긴다 | pubmed_client.py:59 | 0 |
| 16 | `{**사전, "키": 값} \| {...}` | `**`는 사전 내용을 펼쳐 넣고, `\|`는 두 사전을 합친다 | pubmed_client.py:92 | 0 |
| 17 | `[x] = 목록` | 목록에 정확히 1개가 있다고 보고 꺼낸다. 0개·2개면 오류 | tests/test_pubmed_parse.py | 0 |
| 18 | `def __call__(self, ...)` | 객체를 함수처럼 부를 수 있게 한다. 테스트에서 가짜 함수 대신 쓴다 | tests/test_pubmed_client.py | 0 |
| 19 | `frozenset({...})` + `.intersection(목록)` | 바꿀 수 없는 집합. 다른 목록과 겹치는 게 하나라도 있는지 빠르게 본다 | module_a/grade_evidence.py | 0 |
| 20 | `for _, j in 짝목록` | `_`는 "이 값은 안 쓴다"는 표시. 짝 중 필요한 쪽만 꺼낸다 | module_a/grade_evidence.py | 0 |
| 21 | `enumerate(목록, start=1)` | 항목과 함께 1부터 세는 번호를 준다 | module_a/write_queries.py | 0 |
| 22 | `ThreadPoolExecutor` + `pool.map(함수, 목록)` | 일을 여러 작업자에게 동시에 맡기고, 결과는 원래 순서대로 모은다 | module_a/grade_options.py | 0 |
