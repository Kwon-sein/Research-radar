#!/usr/bin/env python3
"""Generate a monthly Research Radar JSON file with the OpenAI Responses API.

The script keeps the researcher's profile stable, asks the model to research the
latest primary sources with web search, validates the result with Pydantic, then
atomically replaces data/research_topics.json. The previous edition is archived.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "research_topics.json"
ARCHIVE_DIR = ROOT / "data" / "archive"

PROFILE: dict[str, Any] = {
    "name": "개인화 기준",
    "description": (
        "DBMS 튜닝·벡터 검색·실험 시스템 경험을 보유한 연구자가 "
        "새로운 주제를 탐색한다는 기준으로 평가했습니다."
    ),
    "legend": {
        "hotness": "최근 학회·워크숍·산업 시스템에서의 등장 빈도와 성장성",
        "fit": "현재 경험을 활용해 비교적 빠르게 연구를 시작할 수 있는 정도",
        "novelty": "현재 연구와 얼마나 다른 사고방식과 기술을 요구하는지",
        "difficulty": "프로토타입, 데이터, 컴퓨팅, 평가까지 포함한 진입 난이도",
        "paperability": "명확한 문제·baseline·metric을 구성해 논문화하기 쉬운 정도",
    },
}


class Source(BaseModel):
    label: str = Field(min_length=3, max_length=120)
    url: str = Field(min_length=10, max_length=500)

    @field_validator("url")
    @classmethod
    def valid_url(cls, value: str) -> str:
        if not value.startswith(("https://", "http://")):
            raise ValueError("source URL must start with http:// or https://")
        return value


class Scores(BaseModel):
    hotness: int = Field(ge=1, le=5)
    fit: int = Field(ge=1, le=5)
    novelty: int = Field(ge=1, le=5)
    difficulty: int = Field(ge=1, le=5)
    paperability: int = Field(ge=1, le=5)


class BriefSignal(BaseModel):
    title: str = Field(min_length=5, max_length=100)
    detail: str = Field(min_length=20, max_length=350)
    tag: str = Field(min_length=2, max_length=30)


class MonthlyBrief(BaseModel):
    headline: str = Field(min_length=10, max_length=120)
    summary: str = Field(min_length=80, max_length=900)
    signals: list[BriefSignal] = Field(min_length=4, max_length=6)


class Topic(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    title: str = Field(min_length=4, max_length=100)
    subtitle: str = Field(min_length=10, max_length=180)
    cluster: str = Field(min_length=2, max_length=50)
    domains: list[str] = Field(min_length=2, max_length=5)
    status: str = Field(min_length=2, max_length=30)
    scores: Scores
    oneLine: str = Field(min_length=20, max_length=350)
    whyNow: str = Field(min_length=50, max_length=700)
    researchQuestions: list[str] = Field(min_length=3, max_length=5)
    starter: str = Field(min_length=60, max_length=800)
    risk: str = Field(min_length=20, max_length=500)
    signals: list[str] = Field(min_length=2, max_length=6)
    keywords: list[str] = Field(min_length=3, max_length=8)
    sources: list[Source] = Field(min_length=2, max_length=5)


class GeneratedRadar(BaseModel):
    monthlyBrief: MonthlyBrief
    topics: list[Topic] = Field(min_length=12, max_length=18)

    @field_validator("topics")
    @classmethod
    def unique_topic_ids(cls, topics: list[Topic]) -> list[Topic]:
        ids = [topic.id for topic in topics]
        if len(ids) != len(set(ids)):
            raise ValueError("topic IDs must be unique")
        return topics


def edition_label(today: date) -> str:
    return f"{today.year}년 {today.month}월"


def build_prompt(today: date) -> str:
    return f"""
오늘은 {today.isoformat()}이다. 한국어로 작성하는 개인 연구 트렌드 대시보드의
이번 달 데이터를 만들어라. 먼저 웹 검색을 사용해 최신 자료를 조사하라.

[조사 범위]
- 우선적으로 최근 45일 안에 공개되거나 발표된 연구를 본다.
- 학회 시즌 때문에 최근 45일 자료가 충분하지 않으면 현재 공개된 가장 최신의
  accepted papers, detailed program, proceedings, OpenReview 및 공식 프로젝트 자료를 사용한다.
- 주요 대상: SIGMOD, VLDB/PVLDB, ICDE, CIDR, KDD, WWW, ICLR, ICML, NeurIPS,
  MLSys, ACL, EMNLP, OSDI, SOSP, NSDI, EuroSys, USENIX ATC.
- 데이터베이스에만 한정하지 말고 AI/ML systems, agents, retrieval, evaluation,
  trustworthy AI, software/data systems의 인접 주제를 포함한다.
- 특정 산업·의료·과학 응용 자체가 중심인 너무 동떨어진 주제는 제외한다.

[출처 원칙]
- 논문 제목이나 사실을 만들지 말라.
- 공식 학회 프로그램·proceedings·OpenReview·arXiv·DOI·저자/기관 프로젝트 페이지 등
  검증 가능한 1차 출처를 우선한다.
- 각 주제에 최소 2개의 실제 URL을 넣고, 그중 최소 하나는 1차 출처여야 한다.
- URL을 확인할 수 없으면 그 주제를 포함하지 말라.

[개인화 대상]
- 현재 경험: DBMS parameter tuning, ANN/vector database optimization,
  high-dimensional retrieval, 시스템 실험 및 성능 평가.
- 새 연구 주제를 찾고 있으며 기존 연구의 단순 연장보다 새로운 사고방식을 원한다.
- Semantic Query Optimization에는 어느 정도 관심이 있지만, DB라는 이유만으로 우대하지 않는다.

[점수: 1~5]
- hotness: 최신 탑티어 연구에서 반복적으로 등장하며 성장하는 정도
- fit: 위의 기존 경험을 활용해 시작하기 쉬운 정도
- novelty: 기존 DB tuning/vector search와 얼마나 다른가. 5가 가장 새롭다.
- difficulty: 프로토타입·데이터·GPU·평가 부담. 5가 가장 어렵다.
- paperability: 명확한 문제·baseline·metric으로 논문화하기 쉬운 정도

[내용 구성]
- 서로 겹치지 않는 주제 12~18개를 선정한다.
- 단순 키워드가 아니라 연구자가 실제 프로젝트를 시작할 수 있는 문제 단위로 묶는다.
- 각 주제마다 왜 지금 뜨는지, 구체적 연구 질문 3~5개, 약 4주 안에 가능한 첫 실험,
  가장 큰 위험, 최근 신호와 출처를 작성한다.
- DB·AI·Agents·Systems 중 어느 하나에 치우치지 말고, 의외지만 현실적인 인접 주제를 포함한다.
- status는 '가장 추천', '빠른 시작', '유망', '의외로 추천', '장기 주제',
  '시스템 도전', '고위험' 같은 짧은 한국어 판단을 사용한다.
- 설명은 과장 없이 구체적으로 쓴다. 마케팅 문구는 피한다.
""".strip()


def validate_full_document(document: dict[str, Any]) -> None:
    required = {"updated", "edition", "profile", "monthlyBrief", "topics"}
    missing = required - document.keys()
    if missing:
        raise ValueError(f"missing top-level keys: {sorted(missing)}")
    GeneratedRadar.model_validate(
        {"monthlyBrief": document["monthlyBrief"], "topics": document["topics"]}
    )


def archive_current() -> None:
    if not DATA_PATH.exists():
        return
    current = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    validate_full_document(current)
    archive_key = str(current.get("updated", "unknown"))[:7]
    if len(archive_key) != 7:
        archive_key = "unknown"
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    archive_path = ARCHIVE_DIR / f"{archive_key}.json"
    if not archive_path.exists():
        shutil.copy2(DATA_PATH, archive_path)
        print(f"Archived previous edition: {archive_path.relative_to(ROOT)}")


def atomic_write(document: dict[str, Any]) -> None:
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=DATA_PATH.parent, delete=False, suffix=".tmp"
    ) as temp:
        json.dump(document, temp, ensure_ascii=False, indent=2)
        temp.write("\n")
        temp_path = Path(temp.name)
    try:
        parsed = json.loads(temp_path.read_text(encoding="utf-8"))
        validate_full_document(parsed)
        temp_path.replace(DATA_PATH)
    finally:
        if temp_path.exists():
            temp_path.unlink()


def generate(today: date) -> dict[str, Any]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set")

    model = os.getenv("OPENAI_MODEL", "gpt-5.6").strip() or "gpt-5.6"
    from openai import OpenAI

    client = OpenAI(api_key=api_key)
    print(f"Generating {edition_label(today)} radar with model {model} ...")

    response = client.responses.parse(
        model=model,
        tools=[{"type": "web_search"}],
        input=[
            {
                "role": "system",
                "content": (
                    "You are a rigorous research-trend analyst. Use web search before answering. "
                    "Prefer primary sources, verify dates and URLs, and never fabricate citations. "
                    "Return content in Korean according to the supplied schema."
                ),
            },
            {"role": "user", "content": build_prompt(today)},
        ],
        text_format=GeneratedRadar,
    )

    generated = response.output_parsed
    if generated is None:
        raise RuntimeError("The model returned no parsed output")

    document = {
        "updated": today.isoformat(),
        "edition": edition_label(today),
        "profile": PROFILE,
        "monthlyBrief": generated.monthlyBrief.model_dump(mode="json"),
        "topics": [topic.model_dump(mode="json") for topic in generated.topics],
    }
    validate_full_document(document)
    return document


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Validate the current JSON without calling the API.",
    )
    args = parser.parse_args()

    try:
        if args.validate_only:
            current = json.loads(DATA_PATH.read_text(encoding="utf-8"))
            validate_full_document(current)
            print(f"Valid: {DATA_PATH.relative_to(ROOT)}")
            return 0

        today = date.today()
        document = generate(today)
        archive_current()
        atomic_write(document)
        print(
            f"Updated {DATA_PATH.relative_to(ROOT)} with "
            f"{len(document['topics'])} topics."
        )
        return 0
    except Exception as exc:  # noqa: BLE001 - CLI should surface a clean failure
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
