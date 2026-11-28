"""
test_pubmed_parse.py — efetch XML → PubMedRecord 옮겨 적기를 손으로 만든 XML로 확인한다

  _article()로 만든 <PubmedArticle> 묶음 ──► parse_articles ──► 칸 값 · 빠진 논문 확인

확인하는 것: 구조화 초록 · 안쪽 태그 · MedlineDate 연도 · 초록 없음 · 칸 빠진 논문 제외 · 책 제외
"""

from evidos.pubmed_parse import parse_articles


def _article(pmid: str, title: str = "<ArticleTitle>T</ArticleTitle>", extra: str = "") -> str:
    """<PubmedArticle> 1개. 저널·연도·출판유형은 기본값, 나머지는 extra로 덧붙인다."""
    return f"""<PubmedArticle><MedlineCitation><PMID Version="1">{pmid}</PMID><Article>
      <Journal><Title>JAMA</Title><JournalIssue><PubDate><Year>2025</Year></PubDate></JournalIssue>
      </Journal>{title}{extra}
      <PublicationTypeList><PublicationType>Review</PublicationType></PublicationTypeList>
    </Article></MedlineCitation></PubmedArticle>"""


def _xml(*articles: str) -> bytes:
    return f"<PubmedArticleSet>{''.join(articles)}</PubmedArticleSet>".encode()


def test_parse_structured_abstract_and_inline_tags():
    abstract = """<Abstract><AbstractText Label="IMPORTANCE">Common.</AbstractText>
      <AbstractText Label="CONCLUSIONS">Treat <i>early</i>.</AbstractText></Abstract>"""
    title = "<ArticleTitle><i>H. pylori</i> and bone</ArticleTitle>"
    [record] = parse_articles(_xml(_article("1", title, abstract)))
    assert record.title == "H. pylori and bone"
    assert record.abstract == "IMPORTANCE: Common.\nCONCLUSIONS: Treat early."
    assert (record.journal, record.year, record.publication_types) == ("JAMA", 2025, ["Review"])


def test_parse_medline_date_and_missing_abstract():
    body = _xml(
        _article("1").replace("<Year>2025</Year>", "<MedlineDate>2019 Nov-Dec</MedlineDate>")
    )
    [record] = parse_articles(body)
    assert record.year == 2019
    assert record.abstract is None  # 초록 없음 → 일치로 세지 않는다 (가이드라인 3항)


def test_parse_skips_article_without_title_and_books(caplog):
    book = "<PubmedBookArticle><BookDocument><PMID>9</PMID></BookDocument></PubmedBookArticle>"
    records = parse_articles(_xml(_article("1"), _article("2", title=""), book))
    assert [r.pmid for r in records] == ["1"]
    assert "PMID 2" in caplog.text
