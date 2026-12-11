# 기여 안내

[English](https://github.com/prag-ai/ai-tool-audit/blob/main/CONTRIBUTING.md) · **한국어**

## 개발 환경

```bash
uv sync                                  # 개발 의존성(pytest, pyyaml) 설치
uv run python scripts/build_rules.py     # rules/*.yaml, locales/*.yaml → JSON, docs/rules*.md 생성
uv run pytest -q                         # 시험
```

원본 언어는 영어입니다. 규칙 문구, 사건 설명, 코드 안의 메시지는 영어로 쓰고, 다른 언어는 `locales/` 아래 언어 파일로 둡니다.

## 언어 추가하기

1. `locales/ko.yaml`을 `locales/<코드>.yaml`(예: `ja.yaml`)로 복사하고 맨 위의 `code`와 `name`을 고칩니다.
2. 값을 번역합니다. 키와 `{자리표시}`는 그대로 둡니다.
3. `uv run python scripts/build_rules.py`를 실행하고 `uv run pytest -q`로 시험합니다.

파이썬 코드는 고치지 않습니다. `--lang <코드>`, MCP의 `lang` 인자, HTML 보고서의 언어 전환이 새 파일을 알아서 찾습니다. 빠뜨린 키는 영어로 나오므로 일부만 번역해도 됩니다. 영어 원본에 없는 키가 있으면 빌드가 실패합니다.

## 규칙 추가하기

1. `rules/<도구>.yaml`에 규칙을 영어로 적습니다. 필드는 아래와 같습니다.

```yaml
- id: CC-PERM-005                 # 도구-분류-번호(세 자리)
  tool: claude-code               # 여러 도구가 같은 키를 쓰면 tools: [vscode, cursor]
  title: Every shell command allowed without asking (all of Bash)
  severity: high                  # high·medium·low·info
  status: confirmed               # 공식 문서로 확인하지 못했으면 review
  docs: {kind: [settings]}        # 어느 설정 파일에 적용할지
  detect: {type: list_match, pointer: /permissions/allow, equals: [Bash], regex: ['Bash\(\s*\*\s*\)']}
  why: 왜 위험한지(영어 한두 문장)
  fix: 어떻게 고치는지(영어)
  incidents: [nx-s1ngularity-2025]   # data/incidents.yaml의 ID
  refs: [https://공식 문서 주소]
```

2. `detect.type`은 `equals`, `present`, `list_match`, `file_mode`, `file_exists`, `shell_regex`, `check` 가운데 고릅니다. 틀에 맞지 않으면 `src/ai_tool_audit/checks/`에 함수를 만들고 `type: check`, `name: 함수이름`으로 연결합니다.
3. 근거 사건이 있으면 `data/incidents.yaml`에 날짜·원문 주소·한 줄 요약을 적습니다. **원문을 직접 확인한 사실만** 씁니다.
4. `tests/conftest.py`의 위험 설정(`make_risky`)에 걸려야 할 예를, 안전 설정(`make_safe`)에 걸리면 안 되는 예를 넣고 시험을 추가합니다.
5. 한국어 문구를 `locales/ko.yaml`에 넣습니다. 규칙의 title·why·fix는 `rules` 아래에, 사건의 title·summary는 `incidents` 아래에 둡니다. 한국어 파일은 빠진 것이 없어야 하고, 빠지면 빌드가 실패합니다.
6. 점검 함수에서 결과 문구를 만들 때는 `L("server {name}: version not pinned", name=name)`처럼 영어 문장 하나를 통째로 적습니다. 조각을 이어 붙이지 않습니다. 이 문장의 한국어도 `locales/ko.yaml`의 `messages` 아래에 한 줄 넣습니다.
7. `scripts/build_rules.py`를 실행해 JSON과 규칙 목록 문서를 다시 만듭니다. 영어 출력에 한국어가 섞이면 시험(`test_english_output_has_no_korean`)이 실패합니다.

## 지켜야 할 것

- 점검기는 파일을 바꾸지 않고, 네트워크를 쓰지 않고, 다른 프로그램을 실행하지 않습니다. 이 원칙을 깨는 변경은 받지 않습니다.
- 출력에 비밀값·홈 경로가 나가지 않아야 합니다. 시험 픽스처의 가짜 토큰은 소스에 통째로 적지 말고 조립하세요(`tests/conftest.py` 참고).
- 공식 문서로 확인하지 못한 설정은 `status: review`로 둡니다.
