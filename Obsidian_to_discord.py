import os
import re
import shutil
import time
from pathlib import Path
from unittest import result
import requests
from dotenv import load_dotenv
from google import genai

# .env から設定を読み込む
load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL")
OBSIDIAN_DIR = Path(os.getenv("OBSIDIAN_DAILY_DIR", "./daily_notes"))

# ★ 書いてあってもDiscordまとめには載せない見出し（絵文字なしで指定）
IGNORE_HEADINGS = [
    "明日やること",
    "リンク群",
]


def remove_emojis(text: str) -> str:
    """テキスト内のUnicode絵文字と異体字セレクタを除去する"""
    emoji_pattern = re.compile(
        "["
        "\U0001F1E0-\U0001F1FF"
        "\U0001F300-\U0001F5FF"
        "\U0001F600-\U0001F64F"
        "\U0001F680-\U0001F6FF"
        "\U0001F700-\U0001F77F"
        "\U0001F780-\U0001F7FF"
        "\U0001F800-\U0001F8FF"
        "\U0001F900-\U0001F9FF"
        "\U0001FA00-\U0001FA6F"
        "\U0001FA70-\U0001FAFF"
        "\U00002600-\U000027BF"
        "\uFE0F"
        "]+",
        flags=re.UNICODE,
    )
    return emoji_pattern.sub("", text)


def extract_valid_sections(raw_text: str, ignore_list: list[str]) -> str:
    """# （H1）ごとに分割し、絵文字除去・無視リスト・空欄除外を行う"""
    clean_text = remove_emojis(raw_text)
    sections = []
    current_heading = None
    current_lines = []

    def save_if_valid(heading: str | None, lines: list[str]):
        if not heading or heading in ignore_list:
            return
        meaningful_lines = [
            line for line in lines
            if re.sub(r"^[\s\-\*\[\]xX]+$", "", line) != ""
        ]
        if meaningful_lines:
            body = "\n".join(line.rstrip() for line in lines).strip()
            sections.append(f"# {heading}\n{body}")

    for line in clean_text.splitlines():
        if line.strip() == "---":
            break
        if line.startswith("# ") and not line.startswith("##"):
            save_if_valid(current_heading, current_lines)
            current_heading = line[2:].strip()
            current_lines = []
        else:
            current_lines.append(line)

    save_if_valid(current_heading, current_lines)
    return "\n\n".join(sections)


def get_target_notes() -> list[tuple[Path, str, str]]:
    """フォルダ直下にある未投稿の YYYY-MM-DD.md を古い順で全件返す"""
    candidates = sorted(
        p for p in OBSIDIAN_DIR.glob("????-??-??.md")
        if p.is_file()
    )

    if not candidates:
        raise FileNotFoundError(f"未投稿のデイリーノートが見つかりません: {OBSIDIAN_DIR}")

    results = []
    for file_path in candidates:
        display_date = file_path.stem.replace("-", "/")
        raw_text = file_path.read_text(encoding="utf-8")
        filtered_text = extract_valid_sections(raw_text, IGNORE_HEADINGS)

        if not filtered_text:
            print(f"[スキップ] 有効なセクションが空でした: {file_path.name}")
            continue

        results.append((file_path, filtered_text, display_date))

    return results


def summarize_for_discord(filtered_content: str, display_date: str) -> str:
    """Gemini APIでDiscord投稿用の学習まとめを生成する"""
    client = genai.Client(api_key=GEMINI_API_KEY)

    prompt = f"""
以下のObsidianのデイリーメモをもとに、Discord投稿用の「振り返りまとめ」を作成してください。

【出力ルール】
- 挨拶や前置き（「はい、まとめました」など）は一切書かない
- 事実ベースで誇張しないこと
- 絵文字は使わず、落ち着いたトーンで統一すること
- 入力に含まれる見出し項目だけを整理し、内容がない項目は作らない
- 冒頭は必ず「## {display_date} 振り返り」から始めること
- 各トピックの見出しは必ず見出し2サイズ（## ）にし、短い補足文と箇条書き（- ）を組み合わせて読みやすく整理すること

【最後の締め（必須）】
出力の最後に、必ず以下の見出しを追加して、AIからの短いお返事を添えてください。
## 今日をひとことで
- その日のログに書かれた事実（頑張ったこと・気づき・節目など）を踏まえ、少し温かくねぎらう言葉を1〜2文で添えてください。
- 大げさな表現や説教っぽさは避け、落ち着いた寄り添うトーンにしてください。

【入力メモ】
{filtered_content}
"""
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    return response.text.strip()


def post_to_discord(message: str) -> None:
    """DiscordのWebhookにメッセージを送信する"""
    if len(message) > 2000:
        message = message[:1990] + "\n…(省略)"

    payload = {
        "username": "学習ログまとめBot",
        "content": message,
    }
    res = requests.post(DISCORD_WEBHOOK_URL, json=payload, timeout=10)
    res.raise_for_status()


def move_to_monthly_folder(file_path: Path) -> Path:
    """投稿済みノートを YYYY_MM_daily_logs フォルダへ移動する"""
    year, month, _ = file_path.stem.split("-")
    dest_dir = OBSIDIAN_DIR / f"{year}_{month}_daily_logs"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / file_path.name
    shutil.move(str(file_path), str(dest_path))
    return dest_path


if __name__ == "__main__":
    notes = get_target_notes()
    BATCH_SIZE = 10  # API制限・負荷対策のため1回あたり10件までreturn results[:BATCH_SIZE]処理  
    notes = notes[:BATCH_SIZE]
    print(f"処理対象: {len(notes)}件 -> {[d for _, _, d in notes]}")
    
    for i, (file_path, note_text, date_str) in enumerate(notes):
        print(f"\n--- {date_str} ---")
        summary = summarize_for_discord(note_text, date_str)
        print(summary)

        post_to_discord(summary)
        moved_path = move_to_monthly_folder(file_path)
        print(f"[投稿＆移動完了] {date_str} -> {moved_path.parent.name}/{moved_path.name}")

        # 最後の1件以外はAPI制限対策で待機
        if i < len(notes) - 1:
            time.sleep(5)

    print("\n全件の処理が完了しました！")