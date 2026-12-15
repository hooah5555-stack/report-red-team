# report-red-team

기획서 · 제안서 · 보고서를 제출하기 전에 **의사결정자의 눈으로 허점을 먼저 찾아 주는** Claude 스킬입니다.

결정권자 · 재무 담당 · 실행 담당 · 반대자의 네 관점으로 문서를 읽고 5개 항목(결론 명확성·근거의 힘·숫자 정합성·반론과 리스크·실행 가능성)으로 채점합니다. 결과는 **판정 → 먼저 고칠 3가지 → 교체 문구 → 지적과 수정안 → 숫자 재계산 → 예상 질문** 순의 HTML 리포트로 나옵니다.

![샘플 리포트 화면](examples/sample-report.png)

## 특징

- **가짜 인용 차단:** 지적에 인용한 문장이 원문에 없으면 리포트를 만들지 않습니다.
- **숫자 재계산:** 합계, 비율, 기간을 식으로 다시 계산해 문서의 값과 비교합니다.
- **고칠 문장까지 제공:** 지적마다 수정안을 붙이고, 모르는 수치는 지어내지 않고 `[확인 필요]`로 남깁니다.

## 구성

```
report-red-team/
├── SKILL.md                     # 맥락·역할·평가 기준·도구·진행 규칙·출력 형식·하지 말 것
├── references/
│   ├── rubric.md                # 점수별 기준, 근거 등급, 자주 나타나는 논리 오류
│   └── analysis-schema.md       # 분석 결과를 적는 JSON 형식
├── assets/
│   └── sample-proposal.txt      # 시험용 가상 제안서
├── scripts/
│   └── build_report.py          # 인용 대조 + 재계산 + 판정 + HTML 생성
├── examples/                    # 가상 제안서로 만든 결과물
│   ├── sample-analysis.json
│   ├── sample-report.html
│   └── sample-report.png
├── EVAL-LOG.md                  # 비평, 스킬 적용·미적용 비교, 개선 기록, 한계
└── LICENSE                      # MIT
```

## 사용 예

문서를 올리거나 붙여넣고 이렇게 말합니다.

- "이 제안서 내일 제출해도 될까?"
- "이 보고서 허점 찾아줘"
- "임원이 뭘 물어볼까?"

## 리포트 직접 만들어 보기

```bash
python3 scripts/build_report.py assets/sample-proposal.txt examples/sample-analysis.json report.html
```

필요 도구: Python 3. 추가로 설치할 라이브러리는 없습니다.

## 검증 결과

결함 10개를 넣은 가상 제안서로 스킬 적용과 미적용을 1회씩 비교했습니다. **두 쪽 모두 10개를 찾았습니다.** 이 스킬의 장점은 더 많이 찾는 데 있지 않고, 같은 기준과 형식으로 근거를 확인할 수 있게 검토하는 데 있습니다. 자세한 과정과 한계는 [EVAL-LOG.md](EVAL-LOG.md)에 있습니다.

## 설치

- **Claude 앱:** 이 폴더를 zip으로 압축해 스킬 관리 화면에서 업로드합니다.
- **Claude Code:** 폴더째 `~/.claude/skills/report-red-team/`에 넣습니다.

## 주의

법률 · 세무 · 의료 · 투자 판단을 대신하지 않습니다. 회사 문서를 검토할 때는 소속 회사의 AI 사용 규정을 먼저 확인하세요.

## 라이선스

[MIT](LICENSE)
