#!/usr/bin/env python3
"""夜 20:00 の「過去問」投稿のための、過去問データ（ユーザーから受け取った Excel）の道具。

過去問データは自治体の試験問題をまとめたもので、このリポジトリ（公開）には置かない。
置き場所は次の順で探す：
  1. 環境変数 KAKOMON_XLSX
  2. /root/manapro-private/kakomon.xlsx
  3. /root/.claude/uploads/*/*.xlsx のうち、シート「2026年度（教職教養）」を含むもの（新しい順）
見つからなければ、ユーザーに Excel（作業用_修正済み.xlsx）をもう一度チャットに添付してもらう。

使い方（リポジトリの直下で）:
  python3 .claude/skills/manapro-x-autopost/scripts/kakomon.py list [--max 40] [--pref 東京都]
      まだ使っていない過去問のうち、投稿の形にして X換算280以内に収まるものを短い順に表示
  python3 .claude/skills/manapro-x-autopost/scripts/kakomon.py show K0123
      問題の全文・正答・備考・出典の表示と、投稿の形にした本文（文字数つき）
  python3 .claude/skills/manapro-x-autopost/scripts/kakomon.py used
      週次ファイル（- kakomon: Kxxxx）で使った過去問の一覧
  python3 .claude/skills/manapro-x-autopost/scripts/kakomon.py verify brands/manabiya-project/週次/2026-W53.md
      週次ファイルの過去問の投稿を、データと照合する（問題文が原文どおりか、出典の表示、正解の一致、使い回しがないか）

ID は Excel のシート「2026年度（教職教養）」の行番号（K0002 = 2行目）。Excel を差し替えたときは、
used の一覧と問題文で、同じ問題を二度使わないように確かめる（validate の類似度チェックでも止まる）。
"""
import glob
import os
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
from x_tool import weighted_len  # noqa: E402

SHEET = "2026年度（教職教養）"
HT = "#教員採用試験 #教採過去問"
WEEKS = ROOT / "brands" / "manabiya-project" / "週次"


def find_xlsx():
    cands = [os.environ.get("KAKOMON_XLSX", ""), "/root/manapro-private/kakomon.xlsx"]
    cands += sorted(glob.glob("/root/.claude/uploads/*/*.xlsx"), key=os.path.getmtime, reverse=True)
    import openpyxl
    for c in cands:
        if c and os.path.exists(c):
            try:
                wb = openpyxl.load_workbook(c, read_only=True, data_only=True)
            except Exception:
                continue
            if SHEET in wb.sheetnames:
                return c, wb
    sys.exit("過去問データの Excel が見つかりません。ユーザーに「作業用_修正済み.xlsx」をチャットに添付してもらってください。")


def norm_body(s):
    s = str(s).replace("\r", "")
    s = re.sub(r"[ \u3000\t]+", " ", s)
    lines = [ln.strip() for ln in s.split("\n")]
    return "\n".join(ln for ln in lines if ln)


def squash(s):
    return re.sub(r"\s", "", s)


def load():
    path, wb = find_xlsx()
    ws = wb[SHEET]
    rows = []
    for i, r in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        if not r or not r[0]:
            continue
        pref, year, _code, qno, body, correct, memo = (list(r) + [None] * 7)[:7]
        rows.append({"id": f"K{i:04d}", "pref": str(pref).strip(),
                     "year": str(year).replace(" ", "") if year else "",
                     "qno": "" if qno is None else str(qno).strip(),
                     "body": norm_body(body or ""), "correct": "" if correct is None else str(correct).strip(),
                     "memo": memo or ""})
    # 問番号は、整数で、同じ試験の中で重ならないときだけ表示する（広島県の 1-2、沖縄県の am-3 などは表示しない）
    cnt = Counter((x["pref"], x["year"], x["qno"]) for x in rows)
    for x in rows:
        year = x["year"]
        if re.fullmatch(r"R(\d+)", year):
            year = f"令和{re.fullmatch(r'R(\d+)', year).group(1)}年"
        x["year_label"] = year
        x["label"] = f"{x['pref']} {year}" + (f" 問{x['qno']}" if re.fullmatch(r"\d+", x["qno"]) and cnt[(x["pref"], x["year"], x["qno"])] == 1 else "")
        x["usable"], x["why"] = True, ""
        if not year:
            x["usable"], x["why"] = False, "年度が空欄（出典をはっきり示せない）"
        elif not x["correct"]:
            x["usable"], x["why"] = False, "正答が空欄"
        elif "要確認" in str(x["memo"]):
            x["usable"], x["why"] = False, "備考に「要確認」がある"
    return path, rows


def post_text(x):
    return f"【教採 過去問｜{x['label']}】\n\n{x['body']}\n\n答えは21:00に。\n\n{HT}"


def used_ids():
    used = {}
    for f in sorted(WEEKS.glob("*.md")):
        for pid, kid in re.findall(r"- id: (\S+)\n(?:- [^\n]*\n)*?- kakomon: (K\d{4})", f.read_text(encoding="utf-8")):
            used.setdefault(kid, []).append((f.name, pid))
    return used


def cmd_list(args):
    _, rows = load()
    used = used_ids()
    mx = int(args[args.index("--max") + 1]) if "--max" in args else 40
    pref = args[args.index("--pref") + 1] if "--pref" in args else None
    c = [(weighted_len(post_text(x)), x) for x in rows
         if x["usable"] and x["id"] not in used and (not pref or x["pref"] == pref)]
    fit = sorted([t for t in c if t[0] <= 280], key=lambda t: t[0])
    print(f"未使用で使えるもの {len(c)}問のうち、X換算280以内に収まるもの {len(fit)}問（使用済み {len(used)}問）")
    for w, x in fit[:mx]:
        print(f"{x['id']}  {w:3d}  {x['label']:<16} 正答 {x['correct']:<6} {x['body'][:40].replace(chr(10), ' ')}")


def cmd_show(args):
    _, rows = load()
    by = {x["id"]: x for x in rows}
    for kid in args:
        x = by.get(kid)
        if not x:
            print(f"{kid}: ありません")
            continue
        t = post_text(x)
        print(f"== {kid}  {x['label']}  正答 {x['correct']}  使える: {'はい' if x['usable'] else 'いいえ（' + x['why'] + '）'}")
        if x["memo"]:
            print(f"備考: {x['memo']}")
        print(f"使用: {used_ids().get(kid, 'なし')}")
        print(f"--- 投稿の形（X換算 {weighted_len(t)}/280）\n{t}\n")


def cmd_used(_args):
    for kid, where in sorted(used_ids().items()):
        print(kid, where)


def cmd_verify(args):
    week = Path(args[0])
    _, rows = load()
    by = {x["id"]: x for x in rows}
    md = week.read_text(encoding="utf-8")
    posts = {}
    for p in re.split(r"\n## ", md)[1:]:
        g = lambda k: (re.search(rf"- {k}: (.+)", p) or [None, ""])[1].strip()  # noqa: E731
        body = re.search(r"```text\n(.*?)```", p, re.S)
        posts[g("id")] = {"kind": g("kind"), "kakomon": g("kakomon"), "answer_for": g("answer_for"),
                          "status": g("status"), "text": body.group(1) if body else ""}
    used = used_ids()
    ng = 0
    seen = Counter(p["kakomon"] for p in posts.values() if p["kind"] == "過去問")
    for pid, p in posts.items():
        if p["kind"] != "過去問" or p["status"] == "却下":
            continue
        x = by.get(p["kakomon"])
        if not x:
            print(f"NG {pid}: kakomon（過去問ID）がないか、データにありません（{p['kakomon'] or '未記入'}）")
            ng += 1
            continue
        errs = []
        if not x["usable"]:
            errs.append(f"この過去問は使えません（{x['why']}）")
        if squash(x["body"]) not in squash(p["text"]):
            errs.append("問題文が過去問データの原文と一致しません（改変しないでください）")
        if f"｜{x['label']}】" not in p["text"]:
            errs.append(f"見出しの出典の表示が「{x['label']}」になっていません")
        if seen[p["kakomon"]] > 1:
            errs.append("同じ過去問が週内に2回あります")
        others = [w for w in used.get(p["kakomon"], []) if w[0] != week.name]
        if others:
            errs.append(f"ほかの週ですでに使っています（{others}）")
        ans = [a for a in posts.values() if a["answer_for"] == pid]
        if len(ans) != 1:
            errs.append("解答の投稿が1本ではありません")
        else:
            m = re.search(r"正解は\s*(\S+?)(?:「|\s|$)", ans[0]["text"])
            if not m or m.group(1) != x["correct"]:
                errs.append(f"解答の「正解は …」が過去問データの正答「{x['correct']}」と一致しません")
            if x["label"] not in ans[0]["text"]:
                errs.append(f"解答の投稿に出典（{x['label']}）がありません")
        for e in errs:
            print(f"NG {pid} ({p['kakomon']}): {e}")
        ng += len(errs)
        if not errs:
            print(f"OK {pid} ({p['kakomon']} {x['label']}) 正答 {x['correct']}")
    print(f"NG {ng}件")
    return ng


if __name__ == "__main__":
    cmds = {"list": cmd_list, "show": cmd_show, "used": cmd_used, "verify": cmd_verify}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    sys.exit(1 if cmds[sys.argv[1]](sys.argv[2:]) else 0)
