#!/usr/bin/env python3
"""e-Gov 法令検索 API から条文を取得して、本文を表示・保存する。

使い方:
  python3 egov_article.py <法令ID> <条> [保存先ディレクトリ]
  例: python3 egov_article.py 418AC0000000120 16 /tmp/law

保存先を指定すると <法令ID>-<条>.xml を保存する（verify_week.py の照合に使う）。
主な法令ID:
  教育基本法 418AC0000000120 / 学校教育法 322AC0000000026 / 学校教育法施行規則 322M40000080011
  地方公務員法 325AC0000000261 / 教育公務員特例法 324AC0000000001
  地方教育行政の組織及び運営に関する法律 331AC0000000162 / 学校保健安全法 333AC0000000056
  いじめ防止対策推進法 425AC1000000071 / 児童虐待の防止等に関する法律 412AC1000000082
  日本国憲法 321CONSTITUTION
ネットワーク: laws.e-gov.go.jp が環境の許可リストに入っている必要がある。
"""
import re
import sys
import urllib.request
from pathlib import Path


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(2)
    law_id, art = sys.argv[1], sys.argv[2]
    url = f"https://laws.e-gov.go.jp/api/1/articles;lawId={law_id};article={art}"
    xml = urllib.request.urlopen(url, timeout=30).read().decode("utf-8")
    code = re.search(r"<Code>(\d)</Code>", xml)
    if not code or code.group(1) != "0":
        print(f"取得できませんでした（{url}）。この条文は問題に使わないこと。")
        sys.exit(1)
    if len(sys.argv) > 3:
        out = Path(sys.argv[3])
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{law_id}-{art}.xml").write_text(xml, encoding="utf-8")
    for tag, text in re.findall(r"<(ArticleCaption|ParagraphNum|ItemTitle|Sentence)[^>]*>(.*?)</\1>", xml, re.S):
        text = re.sub(r"<[^>]+>|\s", "", text)
        if text:
            print(text)


if __name__ == "__main__":
    main()
