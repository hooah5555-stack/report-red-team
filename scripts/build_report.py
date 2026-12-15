#!/usr/bin/env python3
"""분석 JSON을 검증하고 HTML 리포트를 만든다.
사용법: build_report.py 원문.txt 분석.json 결과.html   (표준 라이브러리만 사용)"""
import ast, json, operator, re, sys
from html import escape

CRITICS = {"블랙": "사업 가치와 결론", "레드": "논리와 반론", "블루": "숫자와 근거", "실버": "현장 실행 가능성", "골드": "상대와 의사결정"}
PASS, FLOOR = 9.5, 9  # 제출 가능에 필요한 평점 / 비평가별 최저점
SEVERITY = ("치명", "중요", "경미")
KINDS = {"확정": "불일치", "가정": "가정 적용 시 다름", "단위": "단위 오류"}
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}

def calc(expr):
    """사칙연산만 계산한다. eval을 쓰지 않아 임의 코드가 실행되지 않는다."""
    def go(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float): return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS: return OPS[type(n.op)](go(n.left), go(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub): return -go(n.operand)
        raise ValueError("사칙연산만 가능")
    return go(ast.parse(expr, mode="eval").body)

def squash(s): return re.sub(r"\s+", "", s)

def wrong(d): return sum(not n["ok"] and n.get("kind", "확정") != "가정" for n in d.get("numbers", []))

def validate(src, d):
    errors, text = [], squash(src)
    for key in ("title", "reader", "decision", "summary"):
        if not d.get(key): errors.append(f"{key}: 비어 있음")
    if set(d.get("scores", {})) != set(CRITICS):
        errors.append("scores: 블랙·레드·블루·실버·골드가 모두 있어야 함")
    else:
        for k, v in d["scores"].items():
            if not (isinstance(v, list) and len(v) == 2 and isinstance(v[0], (int, float)) and 0 <= v[0] <= 10 and v[1]):
                errors.append(f"scores.{k}: [0~10 점수, 이유] 형식이어야 함")
    for sec in ("strengths", "findings", "numbers", "claims"):
        for i, x in enumerate(d.get(sec, []), 1):
            q = x.get("quote")
            if q is None and sec == "findings" and x.get("problem", "").startswith("문서에 없음:"): continue
            for one in (q if isinstance(q, list) and q else [q]):
                if not one or squash(one) not in text: errors.append(f"{sec} {i}번: 원문에 없는 인용 → {one}")
    if d.get("findings") and not all((d.get("rewrite") or {}).get(k) for k in ("text", "note")):
        errors.append("rewrite: 지적이 있으면 교체 문구(text, note)가 필요")
    for i, f in enumerate(d.get("findings", []), 1):
        if f.get("severity") not in SEVERITY: errors.append(f"findings {i}번: 심각도는 치명·중요·경미")
        if f.get("critic") not in CRITICS: errors.append(f"findings {i}번: critic은 블랙·레드·블루·실버·골드")
        for k in ("title", "action", "problem", "fix"):
            if not f.get(k): errors.append(f"findings {i}번: {k} 없음")
    for i, c in enumerate(d.get("claims", []), 1):
        if c.get("grade") not in tuple("ABCD"): errors.append(f"claims {i}번: 등급은 A~D")
    for i, n in enumerate(d.get("numbers", []), 1):
        try:
            n["actual"] = calc(n["expr"])
            n["ok"] = abs(n["actual"] - n["stated"]) <= abs(n["stated"]) * n.get("tolerance", 0.01) + 1e-9
        except (ValueError, SyntaxError, ZeroDivisionError, KeyError, TypeError) as e:
            errors.append(f"numbers {i}번: 계산 불가 ({e})")
        if n.get("kind", "확정") not in KINDS: errors.append(f"numbers {i}번: kind는 확정·가정·단위")
    for i, t in enumerate(d.get("tipping", []), 1):
        if not all(t.get(k) for k in ("label", "assumption", "meaning")): errors.append(f"tipping {i}번: label·assumption·meaning 필요")
        try: t["actual"] = calc(t["expr"])
        except (ValueError, SyntaxError, ZeroDivisionError, KeyError, TypeError) as e: errors.append(f"tipping {i}번: 계산 불가 ({e})")
    if not errors:
        vals = {k: v[0] for k, v in d["scores"].items()}
        if wrong(d) and vals["블루"] >= FLOOR: errors.append("숫자 불일치가 있는데 블루가 9점 이상")
        for i, f in enumerate(d.get("findings", []), 1):
            if f["severity"] != "경미" and vals[f["critic"]] >= FLOOR:
                errors.append(f"findings {i}번: {f['critic']}이(가) {f['severity']} 지적을 내고 9점 이상을 줌")
    for sec, lo, hi in (("findings", 0, 8), ("claims", 3, 6), ("questions", 5, 5), ("premortem", 3, 3)):
        if not lo <= len(d.get(sec, [])) <= hi: errors.append(f"{sec}: {lo}~{hi}개여야 함 (현재 {len(d.get(sec, []))}개)")
    return errors

def judge(d):
    vals = [d["scores"][k][0] for k in CRITICS]
    score = int(sum(vals) / len(vals) * 10 + 1e-9) / 10  # 내림: 9.46점이 9.5점으로 보이지 않게 한다
    fatal = sum(f["severity"] == "치명" for f in d.get("findings", []))
    major = sum(f["severity"] == "중요" for f in d.get("findings", []))
    if score >= PASS and min(vals) >= FLOOR and not fatal and not major: return score, fatal, "제출 가능", "go"
    if score >= 6 and fatal <= 2: return score, fatal, "수정 후 제출", "fix"
    return score, fatal, "재작성 권고", "stop"

CSS = """
:root{--ink:#1b2430;--sub:#5b6675;--line:#d9dee5;--bg:#f4f6f8;--red:#b3261e;--amber:#8a5a00;--green:#1e6b45}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);line-height:1.65;word-break:keep-all;overflow-wrap:anywhere;
font-family:Pretendard,"Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR","Noto Sans CJK KR",sans-serif}
main{max-width:880px;margin:32px auto;background:#fff;padding:48px 56px;border:1px solid var(--line)}
h1{font-size:28px;line-height:1.35;margin:0 0 12px}h2{font-size:20px;margin:48px 0 16px;padding-top:20px;border-top:2px solid var(--ink)}h3{font-size:17px;margin:0 0 8px}
p{margin:0 0 8px}.meta{color:var(--sub);font-size:14px}.verdict{display:flex;gap:32px;align-items:center;margin:28px 0;padding:24px;background:var(--bg)}
.num{font-size:48px;font-weight:700;line-height:1;white-space:nowrap}.num small{font-size:16px;color:var(--sub);font-weight:400}
.label{font-size:22px;font-weight:700}.go{color:var(--green)}.fix{color:var(--amber)}.stop{color:var(--red)}
.bar{display:grid;grid-template-columns:120px 1fr 40px;gap:4px 12px;align-items:center;margin-bottom:14px}.track{height:8px;background:#e6eaef}.track i{display:block;height:100%;background:var(--ink)}
.bar>b:last-of-type{text-align:right}.bar span{grid-column:2/4;color:var(--sub);font-size:14px}
.finding{padding:20px 0;border-bottom:1px solid var(--line);break-inside:avoid}.tag{font-size:13px;font-weight:700;margin-right:8px}.치명{color:var(--red)}.중요{color:var(--amber)}.경미{color:var(--sub)}
blockquote{margin:8px 0;padding:8px 14px;background:var(--bg);color:var(--sub);font-size:15px}blockquote.copy{color:var(--ink);font-size:16px;padding:16px 20px}
.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:15px}th,td{text-align:left;vertical-align:top;padding:10px 12px 10px 0;border-bottom:1px solid var(--line)}th{font-size:13px;color:var(--sub);white-space:nowrap}
.nowrap{white-space:nowrap}footer{margin-top:40px;color:var(--sub);font-size:13px}
@media(max-width:640px){main{margin:0;padding:28px 20px;border:0}.verdict{flex-direction:column;align-items:flex-start;gap:12px}.bar{grid-template-columns:96px 1fr 36px}}
@media print{body{background:#fff}main{border:0;margin:0;padding:0;max-width:none}}
"""

def table(head, rows):
    return ("<div class=scroll><table><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr>"
            + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table></div>")

def render(d):
    e = lambda x: escape(str(x))
    score, fatal, label, cls = judge(d)
    h = [f"<h1>{e(d['title'])}</h1><p class=meta>읽는 사람: {e(d['reader'])}<br>요청하는 결정: {e(d['decision'])}</p>",
         f"<div class=verdict><div class=num>{score}<small> / 10</small></div><div><div class='label {cls}'>{label}</div><p>{e(d['summary'])}</p></div></div>"]
    F = d.get("findings", [])
    if F: h.append("<h3>가장 먼저 고칠 것</h3><ol>" + "".join(f"<li><b>{e(f['title'])}</b><br>{e(f['action'])}</li>" for f in F[:3]) + "</ol>")
    if d.get("rewrite"):
        h.append(f"<h2>붙여넣을 교체 문구</h2><blockquote class=copy>{e(d['rewrite']['text'])}</blockquote><p class=meta>{e(d['rewrite']['note'])}</p>")
    if d.get("strengths"):
        h.append("<h2>그대로 둘 강점</h2>" + "".join(f"<blockquote>{e(s['quote'])}</blockquote><p>{e(s['note'])}</p>" for s in d["strengths"]))
    h.append(f"<h2>비평가별 점수</h2><p class=meta>제출 가능 기준: 평점 {PASS} 이상, 모든 비평가 {FLOOR}점 이상, 치명·중요 지적 0건</p>")
    for k, w in CRITICS.items():
        s, why = d["scores"][k]
        h.append(f"<div class=bar><b>{k}</b><div class=track><i style='width:{s*10}%'></i></div><b>{s}</b><span><b>{w}</b> {e(why)}</span></div>")
    h.append(f"<h2>지적과 수정안 {len(F)}건</h2>")
    for f in F:
        qs = f.get("quote") or []
        q = "".join(f"<blockquote>{e(x)}</blockquote>" for x in (qs if isinstance(qs, list) else [qs]))
        h.append(f"<div class=finding><h3><span class='tag {f['severity']}'>{f['severity']}</span>{e(f['title'])}</h3><p class=meta>{f['critic']}: {CRITICS[f['critic']]}</p>{q}<p>{e(f['problem'])}</p><p><b>수정안</b> {e(f['fix'])}</p></div>")
    if d.get("numbers"):
        h.append("<h2>숫자 재계산</h2>" + table(("항목", "문서", "재계산", "식", "결과"), [
            (e(n["label"]), f"<span class=nowrap>{n['stated']:g}{e(n.get('unit',''))}</span>", f"<span class=nowrap>{round(n['actual'],1):g}{e(n.get('unit',''))}</span>", e(n["expr"]),
             "<b class=go>일치</b>" if n["ok"] else f"<b class='{'fix' if n.get('kind') == '가정' else 'stop'} nowrap'>{KINDS[n.get('kind', '확정')]}</b>") for n in d["numbers"]]))
    if d.get("tipping"):
        h.append("<h2>결론이 뒤집히는 지점</h2>" + table(("항목", "값", "식", "가정", "의미"), [
            (e(t["label"]), f"<b class=nowrap>{round(t['actual'],1):g}{e(t.get('unit',''))}</b>", e(t["expr"]), e(t["assumption"]), e(t["meaning"])) for t in d["tipping"]]))
    if d.get("claims"):
        h.append("<h2>핵심 주장의 근거</h2>" + table(("주장", "등급", "보강할 근거"), [(e(c["quote"]), f"<b>{c['grade']}</b>", e(c["need"])) for c in d["claims"]])
                 + "<p class=meta>A 직접 증거, B 한계가 있는 증거, C 간접 증거, D 출처 없음</p>")
    if d.get("questions"):
        h.append("<h2>회의에서 나올 질문</h2>" + "".join(f"<div class=finding><h3>{e(q['q'])}</h3><p class=meta>{e(q['who'])}</p><p>{e(q['a'])}</p></div>" for q in d["questions"]))
    if d.get("premortem"):
        h.append("<h2>1년 뒤 실패했다면</h2>" + table(("원인", "조기 신호", "예방책"), [(e(p["cause"]), e(p["signal"]), e(p["guard"])) for p in d["premortem"]]))
    h.append("<footer>인용문은 원문과 자동 대조했습니다. 문서 밖의 사실은 별도 확인이 필요합니다.</footer>")
    return f"<!DOCTYPE html><html lang=ko><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>레드팀 리포트: {e(d['title'])}</title><style>{CSS}</style></head><body><main>{''.join(h)}</main></body></html>"

def main(src, js, out):
    with open(src, encoding="utf-8-sig") as f: text = f.read()
    with open(js, encoding="utf-8-sig") as f: d = json.load(f)
    errors = validate(text, d)
    if errors: sys.exit("검증 실패, 리포트를 만들지 않음\n- " + "\n- ".join(errors))
    with open(out, "w", encoding="utf-8") as f: f.write(render(d))
    s, fatal, label, _ = judge(d)
    bad = wrong(d)
    print(f"검증 통과: 평점 {s}점, {label}, 치명 {fatal}건, 숫자 불일치 {bad}건 → {out}")

if __name__ == "__main__":
    if len(sys.argv) != 4: sys.exit(__doc__)
    main(*sys.argv[1:])
