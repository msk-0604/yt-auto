# yt-auto

60代以上向け「通信費（格安SIM・光回線）」のYouTube×アフィリエイトを、Claude Codeで毎週自動運用するためのリポジトリ。
運用ルールと毎週の手順は `CLAUDE.md`。

## オーナーがやること
- 毎週：`output/` の新しい動画を確認して、YouTubeに予約投稿（概要欄は `description.txt` をそのまま貼る）
- 月1回：もしもアフィリエイトの成果CSVを `data/asp.csv` として追加
- 提携した案件のリンクを `affiliate_links.json` に追加（Claudeに渡せばOK）

## 動かし方
```
python -m venv venv && ./venv/bin/pip install -r requirements.txt
./venv/bin/python scripts/make_video.py scripts_data/001_sim.json
./venv/bin/python scripts/weekly_report.py data/youtube.csv data/asp.csv
```
ffmpeg と日本語フォント（IPAゴシック）が必要。
