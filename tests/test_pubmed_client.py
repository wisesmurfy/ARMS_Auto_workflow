"""
test_pubmed_client.py — PubMed 요청·재시도를 가짜 PubMed로 확인한다 (인터넷 없음)

  준비한 응답·오류 목록 ──► _request_once 자리에 끼움 ──► search·fetch ──► 결과 / 오류 / 호출 수
  .env는 읽지 않고(load_dotenv 끔), 쉬는 시간은 기록만 한다(time.sleep 끔)

확인하는 것: 보내는 값(관련도순·10건·tool·키) · 검색식 오류 · 429 재시도 · 400 즉시 실패
            · 5xx 끝내 실패 · 깨진 XML · 빈 목록
"""

from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import pytest

from evidos import pubmed_client


class FakePubMed:
    """_request_once를 흉내 낸다. 부를 때마다 준비한 응답(bytes) 또는 오류를 하나씩 꺼낸다."""

    def __init__(self, replies: list):
        self.replies = list(replies)
        self.urls: list[str] = []

    def __call__(self, url: str) -> bytes:
        self.urls.append(url)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    def sent(self, index: int = -1) -> dict[str, str]:
        """보낸 주소의 요청 값. 예) {"term": "...", "sort": "relevance"}"""
        return {k: v[0] for k, v in parse_qs(urlsplit(self.urls[index]).query).items()}


@pytest.fixture
def fake(monkeypatch):
    """가짜 PubMed를 끼우고, 키 없음·쉬지 않음으로 맞춘다. fake.sleeps에 쉰 초를 기록한다."""

    def install(replies: list) -> FakePubMed:
        pubmed = FakePubMed(replies)
        pubmed.sleeps = []
        monkeypatch.setattr(pubmed_client, "_request_once", pubmed)
        monkeypatch.setattr(pubmed_client, "_wait_turn", lambda has_key: None)
        monkeypatch.setattr(pubmed_client.time, "sleep", pubmed.sleeps.append)
        return pubmed

    monkeypatch.setattr(pubmed_client, "load_dotenv", lambda: None)
    monkeypatch.delenv("NCBI_API_KEY", raising=False)
    return install


def _http_error(code: int) -> HTTPError:
    return HTTPError("https://example", code, "error", {}, None)


FETCH_OK = b"""<PubmedArticleSet>
  <PubmedArticle><MedlineCitation><PMID>11</PMID><Article><ArticleTitle>T</ArticleTitle>
    <Journal><Title>JAMA</Title></Journal></Article></MedlineCitation></PubmedArticle>
</PubmedArticleSet>"""
SEARCH_OK = b'{"esearchresult": {"count": "4599", "idlist": ["11", "22"], "querytranslation": "q"}}'


def test_search_sends_relevance_top10_without_key(fake):
    pubmed = fake([SEARCH_OK])
    result = pubmed_client.search("vitamin D AND fracture")
    assert (result.count, result.pmids, result.sort) == (4599, ["11", "22"], "relevance")
    sent = pubmed.sent()
    assert (sent["term"], sent["sort"], sent["retmax"], sent["tool"]) == (
        "vitamin D AND fracture",
        "relevance",
        "10",
        "evidos",
    )
    assert "api_key" not in sent and "email" not in sent


def test_search_sends_key_when_set(fake, monkeypatch):
    monkeypatch.setenv("NCBI_API_KEY", "test-key")
    pubmed = fake([SEARCH_OK])
    pubmed_client.search("x")
    assert pubmed.sent()["api_key"] == "test-key"


def test_search_error_from_pubmed(fake):
    fake([b'{"esearchresult": {"ERROR": "Empty Term"}}'])
    with pytest.raises(pubmed_client.PubMedError, match="Empty Term"):
        pubmed_client.search("((((")


def test_retries_after_429_then_succeeds(fake):
    pubmed = fake([_http_error(429), _http_error(429), SEARCH_OK])
    assert pubmed_client.search("x").count == 4599
    assert len(pubmed.urls) == 3
    assert pubmed.sleeps == [1, 2]


def test_does_not_retry_bad_request(fake):
    pubmed = fake([_http_error(400)])
    with pytest.raises(pubmed_client.PubMedError, match="400"):
        pubmed_client.search("x")
    assert len(pubmed.urls) == 1


def test_gives_up_after_three_server_errors(fake):
    pubmed = fake([_http_error(503)] * 3)
    with pytest.raises(pubmed_client.PubMedError, match="503"):
        pubmed_client.fetch(["11"])
    assert len(pubmed.urls) == 3


def test_fetch_parses_records_and_rejects_broken_xml(fake):
    pubmed = fake([FETCH_OK, b"<broken"])
    assert [r.pmid for r in pubmed_client.fetch(["11", "22"])] == ["11"]
    assert pubmed.sent()["id"] == "11,22"
    with pytest.raises(pubmed_client.PubMedError, match="XML"):
        pubmed_client.fetch(["11"])


def test_fetch_empty_list_makes_no_request(fake):
    pubmed = fake([])
    assert pubmed_client.fetch([]) == []
    assert pubmed.urls == []
