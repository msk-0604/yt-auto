"""YouTube Studio と ASP の CSV から週次レポート(Markdown)を作る。

使い方: python scripts/weekly_report.py data/youtube.csv data/asp.csv
- youtube.csv: YouTube Studio → アナリティクス → 詳細モード → エクスポート(CSV)
- asp.csv:     もしもアフィリエイトの成果レポートをCSVで保存
列名は「タイトル」「視聴回数」「クリック率」「報酬」「プロモーション」などの語を含めば自動で見つける。
"""
import csv
import datetime
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOAL_MONTH = 1_000_000 / 12


def load(path):
    if not path or not os.path.exists(path):
        return []
    for enc in ("utf-8-sig", "cp932"):
        try:
            with open(path, encoding=enc) as f:
                return list(csv.DictReader(f))
        except UnicodeDecodeError:
            continue
    return []


def col(rows, *words):
    if not rows:
        return None
    for k in rows[0]:
        if any(w in k for w in words):
            return k
    return None


def num(v):
    try:
        return float(str(v).replace(",", "").replace("%", "").replace("円", "").strip() or 0)
    except ValueError:
        return 0.0


def main(yt_path, asp_path):
    yt = [r for r in load(yt_path) if not str(r.get(col(load(yt_path), "コンテンツ") or "", "")).startswith("合計")]
    asp = load(asp_path)
    out = [f"# 週次レポート（{datetime.date.today()}）", ""]

    reward_col = col(asp, "報酬")
    status_col = col(asp, "状態", "ステータス")
    promo_col = col(asp, "プロモーション", "広告", "案件")
    total = sum(num(r[reward_col]) for r in asp if reward_col and "否認" not in str(r.get(status_col, "")))
    out += ["## アフィリエイト", f"- 成果の合計：{total:,.0f}円（否認を除く）",
            f"- 月の目標（年100万円）：{GOAL_MONTH:,.0f}円 → 達成率 {total / GOAL_MONTH:.0%}", ""]
    if promo_col and reward_col:
        by = {}
        for r in asp:
            if "否認" in str(r.get(status_col, "")):
                continue
            by.setdefault(r[promo_col], [0, 0.0])
            by[r[promo_col]][0] += 1
            by[r[promo_col]][1] += num(r[reward_col])
        out += ["| 案件 | 件数 | 報酬 |", "|---|---|---|"]
        out += [f"| {k} | {c} | {v:,.0f}円 |" for k, (c, v) in sorted(by.items(), key=lambda x: -x[1][1])]
        out.append("")

    t, v, c = col(yt, "タイトル"), col(yt, "視聴回数"), col(yt, "クリック率")
    if t and v:
        rows = sorted(yt, key=lambda r: -num(r[v]))
        out += ["## 動画", "| 動画 | 再生 | クリック率 |", "|---|---|---|"]
        out += [f"| {r[t]} | {num(r[v]):,.0f} | {r.get(c, '-')} |" for r in rows]
        avg = sum(num(r[v]) for r in rows) / len(rows)
        good = [r[t] for r in rows if num(r[v]) >= avg * 1.5]
        weak = [r[t] for r in rows if c and num(r[c]) and num(r[c]) < 3]
        out += ["", "## 来週の方針"]
        out += [f"- 伸びた動画と同じ型を増やす：{'、'.join(good) or '（まだ差が出ていません）'}"]
        if weak:
            out += [f"- サムネイルとタイトルを作り直す（クリック率3%未満）：{'、'.join(weak)}"]
    else:
        out += ["## 動画", "- YouTubeのCSVがまだありません"]

    path = os.path.join(ROOT, "output", f"report_{datetime.date.today()}.md")
    open(path, "w", encoding="utf-8").write("\n".join(out) + "\n")
    print(path)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None, sys.argv[2] if len(sys.argv) > 2 else None)
