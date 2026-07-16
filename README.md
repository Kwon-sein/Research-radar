# Research Radar — 무료 수동 업데이트 버전

이 버전은 OpenAI API를 사용하지 않습니다. GitHub Pages 배포는 자동으로 수행되고, 월별 연구 내용은 ChatGPT에서 받은 최신 `data/research_topics.json` 파일로 직접 교체합니다.

## 처음 배포

1. GitHub에서 Public 저장소를 만듭니다.
2. 이 폴더 안의 파일을 저장소 최상단에 업로드하고 Commit합니다.
3. `Settings → Pages → Build and deployment → Source`에서 `GitHub Actions`를 선택합니다.
4. `Actions` 탭에서 `Deploy Research Radar`가 실행되는지 확인합니다.
   - 자동 실행되지 않았으면 workflow를 열고 `Run workflow`를 누릅니다.
5. 초록색 체크가 뜨면 `Settings → Pages`에 공개 주소가 표시됩니다.

## 매달 업데이트

1. ChatGPT의 월간 연구 레이더 보고서를 확인합니다.
2. 대화에서 “이번 달 홈페이지용 JSON을 만들어줘”라고 요청합니다.
3. 받은 파일의 이름을 `research_topics.json`으로 유지합니다.
4. GitHub 저장소의 `data/research_topics.json`을 새 파일로 교체하고 Commit합니다.
5. Commit 직후 GitHub Actions가 사이트를 자동 재배포합니다.

API 키와 별도 결제는 필요하지 않습니다.
==
