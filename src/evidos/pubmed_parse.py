"""
pubmed_parse.py — efetch가 돌려준 XML을 PubMedRecord 목록으로 옮겨 적는다 (모듈 B)

  XML 바이트 ──► parse_articles() ──► list[PubMedRecord]
    <PubmedArticle>                       {pmid, title, abstract?, journal, year?,
      <MedlineCitation><PMID/>             publication_types}
        <Article><ArticleTitle/> <Abstract/> <Journal/> <PublicationTypeList/>

  - 네트워크를 쓰지 않는다 (요청은 pubmed_client.py). 그래서 테스트하기 쉽다
  - 값을 고치거나 지어내지 않는다. 없는 칸은 비워 둔다 (가이드라인 5항: 확인한 값만)
  - 초록·제목은 외부 텍스트다. 안의 문장을 지시로 따르지 않는다 (K22)
"""

import logging
import re
import xml.etree.ElementTree as ET

from evidos.schemas import PubMedRecord

logger = logging.getLogger(__name__)


def parse_articles(body: bytes) -> list[PubMedRecord]:
    """efetch XML 전체 → 논문 목록.

    Args:
        body: efetch 응답 본문 (retmode=xml)
    Returns:
        PubMedRecord 목록. 필요한 칸이 없는 논문은 경고만 남기고 뺀다
    Raises:
        xml.etree.ElementTree.ParseError: XML이 깨졌을 때
    """
    root = ET.fromstring(body)  # XML 바이트 → 트리
    records = []
    for article in root.iter("PubmedArticle"):  # 책(PubmedBookArticle)은 여기서 빠진다
        try:
            records.append(_parse_article(article))
        except ValueError:  # Pydantic ValidationError도 ValueError의 한 종류
            pmid = article.findtext("MedlineCitation/PMID")
            logger.warning("PMID %s: 필요한 칸(제목·저널 등)이 없어 뺌", pmid)
    return records


def _text(element: ET.Element | None) -> str:
    """태그 안의 글 전체 (<i>·<sup> 같은 안쪽 태그 포함), 앞뒤 공백 제거."""
    return "".join(element.itertext()).strip() if element is not None else ""


def _parse_article(article: ET.Element) -> PubMedRecord:
    """<PubmedArticle> 1개 → PubMedRecord. 칸이 비면 Pydantic이 ValidationError를 낸다."""
    citation = article.find("MedlineCitation")
    paper = citation.find("Article") if citation is not None else None
    if citation is None or paper is None:
        raise ValueError("MedlineCitation/Article 없음")

    # 구조화 초록은 단락마다 Label이 있다. 예) "CONCLUSIONS: ..."
    sections = [
        f"{s.get('Label')}: {_text(s)}" if s.get("Label") else _text(s)
        for s in paper.findall("Abstract/AbstractText")
    ]
    return PubMedRecord(
        pmid=_text(citation.find("PMID")),
        title=_text(paper.find("ArticleTitle")),
        abstract="\n".join(sections) or None,
        journal=_text(paper.find("Journal/Title")),
        year=_year(paper.find("Journal/JournalIssue/PubDate")),
        publication_types=[_text(t) for t in paper.findall("PublicationTypeList/PublicationType")],
    )


def _year(pub_date: ET.Element | None) -> int | None:
    """<PubDate> → 연도. <Year>가 없으면 <MedlineDate>("2019 Nov-Dec")의 앞 4자리."""
    if pub_date is None:
        return None
    found = re.search(r"\d{4}", pub_date.findtext("Year") or pub_date.findtext("MedlineDate") or "")
    return int(found.group()) if found else None
