#!/usr/bin/env python3
"""週次ファイルの品質チェック（条文の照合と正解の確認）。

使い方:
  python3 verify_week.py <週次ファイル> <条文XMLのディレクトリ>
  例: python3 verify_week.py brands/manabiya-project/週次/2026-W51.md /tmp/law

確かめること:
  - 問題の「」内の引用（… と （　） で区切った各部分）が、取得した条文の原文にあるか
  - 解答の「正解は X「…」」が、対応する問題（answer_for）の選択肢 X と一致するか
  - 空らん問題では、正解を（　）に入れた文が原文にあるか
  - 正解の位置（A〜D）の内訳
過去問（kind 過去問）とその解答は、ここでは照合しない。kakomon.py verify <週次ファイル> で照合する。
条文XMLは egov_article.py <法令ID> <条> <ディレクトリ> で先に保存しておく。
「第三十六条」を「第36条」のように算用数字で書いた引用は、漢数字に直して照合する。
"""
import glob
import re
import sys
from collections import Counter

KAN = "〇一二三四五六七八九"


def kanji_num(n):
    n = int(n)
    out = ""
    for unit, ch in ((100, "百"), (10, "十")):
        d, n = divmod(n, unit)
        if d:
            out += ("" if d == 1 else KAN[d]) + ch
    return out + (KAN[n] if n else "") or KAN[0]


def norm(s):
    return re.sub(r"第(\d+)条", lambda m: f"第{kanji_num(m.group(1))}条", s)


def main():
    week, lawdir = sys.argv[1], sys.argv[2]
    alltext = ""
    for f in glob.glob(lawdir.rstrip("/") + "/*.xml"):
        s = open(f, encoding="utf-8").read()
        alltext += re.sub(r"<[^>]+>|\s", "", "".join(re.findall(r"<Sentence[^>]*>.*?</Sentence>", s, re.S)))
    md = open(week, encoding="utf-8").read()
    problems, ng, letters, kakomon = {}, 0, Counter(), set()
    for p in re.split(r"\n## ", md)[1:]:
        pid = re.search(r"- id: (\S+)", p).group(1)
        kind = re.search(r"- kind: (\S+)", p).group(1)
        body = re.search(r"```text\n(.*?)```", p, re.S).group(1)
        if kind == "過去問":  # 夜の過去問（2026-W53 から）は kakomon.py verify で照合する
            kakomon.add(pid)
            continue
        if kind == "問題":
            for quote in re.findall(r"「([^」]*)」", body):
                for frag in re.split(r"…|（　）", quote):
                    frag = norm(frag.strip("。、"))
                    if len(frag) >= 4 and frag not in alltext:
                        print(f"NG {pid}: 引用が原文にありません「{frag}」")
                        ng += 1
            problems[pid] = (dict(re.findall(r"([A-D])\. ([^\n　]+)", body)), body)
        elif kind == "解答":
            af = re.search(r"answer_for: (\S+)", p).group(1)
            if af in kakomon:
                print(f"-- {pid} -> {af} は過去問の解答（kakomon.py verify で照合）")
                continue
            m = re.search(r"正解は ([A-D])「(.+?)」", body)
            if not m or af not in problems:
                print(f"NG {pid}: 正解の書き方か answer_for を確認してください")
                ng += 1
                continue
            letters[m.group(1)] += 1
            opts, qb = problems[af]
            if opts.get(m.group(1)) != m.group(2):
                print(f"NG {pid}: 正解 {m.group(1)}「{m.group(2)}」が {af} の選択肢と一致しません（{opts}）")
                ng += 1
            if "（　）" in qb:
                q = re.search(r"「([^」]*（　）[^」]*)」", qb)
                if q:
                    seg = [x for x in q.group(1).split("…") if "（　）" in x][0]
                    seg = norm(seg.replace("（　）", m.group(2)).strip("。、"))
                    if seg not in alltext:
                        print(f"NG {pid}: 正解を入れた文が原文にありません「{seg}」")
                        ng += 1
            print(f"OK {pid} -> {af} 正解 {m.group(1)}「{m.group(2)}」")
    print("正解の位置:", dict(sorted(letters.items())))
    total = sum(letters.values())
    if total and max(letters.values()) > total / 2:
        print("NG 同じ記号が半分を超えています")
        ng += 1
    print(f"NG {ng}件")
    sys.exit(1 if ng else 0)


if __name__ == "__main__":
    main()
