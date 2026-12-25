#!/usr/bin/env python3
# 週次ファイル（2026-W53 からの新しい時間割、週43本）を作る生成スクリプトのひな形。
#   毎日 7:00 予想問題 → 8:00 解答、12:00 予想問題 → 13:00 解答、20:00 過去問 → 21:00 解答（21本×2 = 42本）
#   note紹介は 2026-12-25 のユーザーの指示でやめた（PROMO = None のまま。入れると validate がエラーにする）
# 使い方：スクラッチパッドにコピーして、YEAR・WEEK・MON・CHK・Q（予想問題14問）・TARGET・K（過去問7問）・PROMO を書き換えて実行する。
#   Q の各問題は、正解を必ず「A.」に書く（shuffle が TARGET の位置へ動かし、assert で選択肢と正解の一致を確かめる）。
#   K は過去問の ID（kakomon.py list で選ぶ）と、解答の解説（公式の情報で確かめられる範囲で1〜2文）と、解説の根拠。
#   過去問の本文・出典の表示・正答は、過去問データ（kakomon.py）から読み込む（手で写さない＝改変しない）。
import datetime as dt
import re
import sys
from pathlib import Path

REPO = Path("/home/user/manapro-x")
sys.path.insert(0, str(REPO / ".claude/skills/manapro-x-autopost/scripts"))
import kakomon  # noqa: E402

YEAR, WEEK = 2026, 53
MON = dt.date(2026, 12, 28)
CHK = "2026-12-27"
OUT = REPO / f"brands/manabiya-project/週次/{YEAR}-W{WEEK:02d}.md"
EG = "https://laws.e-gov.go.jp/law/"
HT = "#教員採用試験 #教職教養"
HTK = kakomon.HT

# 予想問題 14問：(theme, 問題本文（正解は A に書く）, 正解の表示 A「…」, 解説, 出典, URL)
# 並び：月7:00, 月12:00, 火7:00, 火12:00, …
Q = [
    # ("学校教育法 第37条（小学校の職員）", "…\n\nA. 正解\nB. …\nC. …\nD. …", "A「正解」", "解説", "学校教育法 第37条第1項", EG + "322AC0000000026"),
]
TARGET = ""  # 14文字。A〜D を散らす（同じ記号が7を超えない）

# 過去問 7問（月〜日の 20:00）：(過去問ID, 分野（見出しには出さない。theme 用）, 解説, 解説の根拠)
K = [
    # ("K0595", "教育法規", "学校教育法第1条の「学校」は、幼稚園、小学校、中学校、義務教育学校、高等学校、中等教育学校、特別支援学校、大学及び高等専門学校です。", "学校教育法 第1条（e-Gov 照合）"),
]

# note紹介（週1本だけ。紹介しない週は None）：(曜日 0=月, theme, aim, note, 本文)
PROMO = None

WD = "月火水木金土日"


def shuffle(i, q):
    theme, body, ans, expl, sn, su = q
    opts = re.findall(r"([A-D])\. ([^\n　]+)", body)
    texts = [t for _, t in opts]
    assert len(texts) == 4 and ans[0] == "A", (i, theme)
    correct = texts.pop(0)
    texts.insert("ABCD".index(TARGET[i]), correct)
    it = iter(texts)
    body = re.sub(r"([A-D])\. ([^\n　]+)", lambda m: f"{m.group(1)}. {next(it)}", body)
    assert f"{TARGET[i]}. {correct}" in body and ans[2:-1] == correct, (i, correct, ans)
    return (theme, body, TARGET[i] + ans[1:], expl, sn, su)


def kakomon_answer(x):
    """正答の表示。記号（ア など）で、本文に「ア. …」の選択肢があれば、その中身も添える"""
    m = re.search(rf"(?:^|\n){re.escape(x['correct'])}\. ([^\n]+)", x["body"])
    return f"{x['correct']}「{m.group(1).strip()}」" if m else x["correct"]


def main():
    assert len(Q) == 14 and len(TARGET) == 14 and len(K) == 7, "Q は14問、TARGET は14文字、K は7問"
    qs = [shuffle(i, q) for i, q in enumerate(Q)]
    _, rows = kakomon.load()
    by = {x["id"]: x for x in rows}
    used = kakomon.used_ids()
    for kid, *_ in K:
        assert kid in by and by[kid]["usable"], (kid, by.get(kid, {}).get("why"))
        assert not [w for w in used.get(kid, []) if w[0] != OUT.name], (kid, "使用済み")
    sun = MON + dt.timedelta(days=6)
    out = [f"# X投稿案 {YEAR}-W{WEEK:02d}（{MON:%-m/%-d}〜{sun:%-m/%-d}）", "",
           f"作成日: {CHK}（日曜の週次作成）", "",
           "確認のしかた:",
           "- 毎日 7:00 予想問題→8:00 解答、12:00 予想問題→13:00 解答、20:00 過去問→21:00 解答（2026-W53 からの時間割）。有料noteの紹介はなし。",
           "- 問題と解答は組で登録されます（片方だけでは登録されません）。",
           f"- 予想問題の条文は、e-Gov 法令検索の API で {CHK} に取得した原文と照合しています（各投稿の source）。",
           "- 過去問は、ユーザーから受け取った過去問データ（作業用_修正済み.xlsx）の問題文を改変せずに使い、見出しに自治体と年を示しています（kakomon: 過去問ID）。正解はデータの正答です。",
           "- 本文は X換算280以内。", "",
           "確認してほしい点:", "- （なし）", ""]
    n = 0
    pid = lambda k: f"{YEAR}W{WEEK}-{k}"  # noqa: E731
    for d in range(7):
        day = MON + dt.timedelta(days=d)
        for half, (qt, at, label, when) in enumerate((("07:00", "08:00", "朝", "今朝7:00"), ("12:00", "13:00", "昼", "今日12:00"))):
            theme, body, ans, expl, src_name, src_url = qs[d * 2 + half]
            n += 1
            qid = pid(n)
            src = f"- source: {src_name}（e-Gov 法令検索 {src_url}、{CHK} 照合）"
            out += [f"## {n}. {day:%m/%d}（{WD[d]}）{qt}　{label}の予想問題　{theme}", f"- id: {qid}", f"- datetime: {day} {qt}",
                    "- kind: 問題", f"- theme: {theme}", f"- aim: 条文の言葉で答える練習（{src_name}）", "- note: なし",
                    src, "- status: 未承認", "```text",
                    f"【教採 予想問題｜教育法規】\n\n{body}\n\n答えは{int(at[:2])}:00に。\n\n{HT}", "```", ""]
            n += 1
            out += [f"## {n}. {day:%m/%d}（{WD[d]}）{at}　{label}の解答　{theme}", f"- id: {pid(n)}", f"- datetime: {day} {at}",
                    "- kind: 解答", f"- answer_for: {qid}", f"- theme: {theme} 解答", "- aim: 正解と根拠の条文を確認する", "- note: なし",
                    src, "- status: 未承認", "```text",
                    f"【解答】{when}の予想問題（{theme.split('（')[0]}）\n\n正解は {ans}\n\n{expl}\n\n{HT}", "```", ""]
        kid, field, expl, basis = K[d]
        x = by[kid]
        n += 1
        qid = pid(n)
        src = f"- source: 過去問データ {kid}（{x['label']}。正答はデータの正答）／解説の根拠：{basis}"
        out += [f"## {n}. {day:%m/%d}（{WD[d]}）20:00　夜の過去問　{x['label']}", f"- id: {qid}", f"- datetime: {day} 20:00",
                "- kind: 過去問", f"- kakomon: {kid}", f"- theme: 過去問 {x['label']}（{field}）", "- aim: 実際の試験の問題に触れる", "- note: なし",
                src, "- status: 未承認", "```text", kakomon.post_text(x), "```", ""]
        n += 1
        out += [f"## {n}. {day:%m/%d}（{WD[d]}）21:00　夜の解答　{x['label']}", f"- id: {pid(n)}", f"- datetime: {day} 21:00",
                "- kind: 解答", f"- answer_for: {qid}", f"- theme: 過去問 {x['label']} 解答", "- aim: 正解と根拠を確認する", "- note: なし",
                src, "- status: 未承認", "```text",
                f"【解答】今夜20:00の過去問（{x['label']}）\n\n正解は {kakomon_answer(x)}\n\n{expl}\n\n{HTK}", "```", ""]
        if PROMO and PROMO[0] == d:
            _, theme, aim, note, text = PROMO
            n += 1
            out += [f"## {n}. {day:%m/%d}（{WD[d]}）21:30　有料記事の紹介", f"- id: {pid(n)}", f"- datetime: {day} 21:30",
                    "- kind: note紹介", f"- theme: {theme}", f"- aim: {aim}", f"- note: {note}",
                    "- source: 有料記事リスト.md（記事の無料公開部分の記載）", "- status: 未承認", "```text", text, "```", ""]
    OUT.write_text("\n".join(out), encoding="utf-8")
    print(OUT, "posts:", n, "予想問題の正解:", "".join(q[2][0] for q in qs))


if __name__ == "__main__":
    main()
