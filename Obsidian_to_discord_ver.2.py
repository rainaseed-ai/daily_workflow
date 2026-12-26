import os
import re
from pathlib import Path

import requests
from dotenv import load_dotenv
from google import genai

load_dotenv()

# === 設定 ===
OBSIDIAN_DIR = Path(os.getenv("OBSIDIAN_DAILY_DIR", ""))
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL", "")
MODEL_NAME = "gemini-3.5-flash-lite"

# 要約から除外したい H1 見出し（部分一致）
IGNORE_HEADINGS = [
    "明日やること",
    "リンク群",
]

# Unicode 絵文字・異体字セレクタ除去用（日本語テキストは保持）
EMOJI_PATTERN = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\U00002600-\U000027BF"
    "\U0000FE00-\U0000FE0F"
    "\u200D"
    "]+",
    flags=re.UNICODE,
)


def remove_emojis(text: str) -> str:
    """絵文字・異体字セレクタを除去して空白を整える"""
    cleaned = EMOJI_PATTERN.sub("", text)
    return re.sub(r"[ \t]+", " ", cleaned).strip()


def is_meaningful(text: str) -> bool:
    """記号・空白・箇条書きのハイフンだけの空セクションを除外"""
    stripped = re.sub(r"[\s\-*•・#>_`\[\]()]+", "", text)
    return len(stripped) > 0


def extract_valid_sections(raw_text: str, ignore_headings: list[str]) -> str:
    """前処理：フッター除外・H1分割・除外見出しカット・空セクション除外"""
    # --- 以降のフッターをカット
    body = re.split(r"(?m)^---\s*$", raw_text, maxsplit=1)[0]

    # H1 見出し単位で分割
    sections = re.split(r"(?m)^# ", body)
    valid_blocks = []

    for i, sec in enumerate(sections):
        sec = sec.strip()
        if not sec:
            continue

        if i == 0 and not body.lstrip().startswith("# "):
            # 先頭に見出しがない本文がある場合
            cleaned = remove_emojis(sec)
            if is_meaningful(cleaned):
                valid_blocks.append(cleaned)
            continue

        lines = sec.splitlines()
        heading = remove_emojis(lines[0])
        content = "\n".join(lines[1:]).strip()

        if any(word in heading for word in ignore_headings):
            continue

        cleaned_content = remove_emojis(content)
        if not is_meaningful(cleaned_content):
            continue

        valid_blocks.append(f"# {heading}\n{cleaned_content}")

    return "\n\n".join(valid_blocks)


def get_filtered_today_note() -> tuple[str, str]:
    """フォルダ直下にある最新の YYYY-MM-DD.md を読み込む（サブフォルダは無視）"""
    if not OBSIDIAN_DIR.exists():
        raise FileNotFoundError(f"フォルダが見つかりません: {OBSIDIAN_DIR}")

    candidates = sorted(
        p for p in OBSIDIAN_DIR.glob("????-??-??.md")
        if p.is_file()
    )

    if not candidates:
        raise FileNotFoundError(f"未投稿のデイリーノートが見つかりません: {OBSIDIAN_DIR}")

    latest_file = candidates[-1]
    display_date = latest_file.stem.replace("-", "/")

    raw_text = latest_file.read_text(encoding="utf-8")
    filtered_text = extract_valid_sections(raw_text, IGNORE_HEADINGS)

    if not filtered_text:
        raise ValueError(f"有効なセクションが空でした: {latest_file.name}")

    return filtered_text, display_date


def summarize_for_discord(note_text: str, date_str: str) -> str:
    """Gemini API（v1beta）で振り返り要約を作成"""
    if not GEMINI_API_KEY:
        raise ValueError(".env に GEMINI_API_KEY が設定されていません")

    client = genai.Client(
        api_key=GEMINI_API_KEY,
        http_options={"api_version": "v1beta"},
    )

    prompt = f"""以下は {date_str} のデイリーログです。
Discord投稿用に、内容を簡潔に整理して振り返りまとめを作成してください。
- 事実ベースで誇張しないこと
- 箇条書きで見やすくまとめること
- 冒頭に「## {date_str} 振り返り」を付けること
出力の最後に、必ず以下の見出しを追加してください。
    **■ 今日のひとこと**
    - その日のログに書かれた事実（頑張ったこと・気づき・節目など）を踏まえ、少し温かくねぎらう言葉を1〜2文で添えてください。
    - 大げさな表現や説教っぽさは避け、落ち着いた寄り添うトーンにしてください。

---
{note_text}
"""
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
    )
    return (response.text or "").strip()


def post_to_discord(message: str) -> None:
    """Discord Webhook へ送信（2000文字超なら分割）"""
    if not DISCORD_WEBHOOK_URL:
        raise ValueError(".env に DISCORD_WEBHOOK_URL が設定されていません")

    for i in range(0, len(message), 1900):
        chunk = message[i : i + 1900]
        res = requests.post(
            DISCORD_WEBHOOK_URL,
            json={"content": chunk},
            timeout=15,
        )
        res.raise_for_status()


if __name__ == "__main__":
    note_text, date_str = get_filtered_today_note()
    print(f"対象ノート: {date_str}")

    summary = summarize_for_discord(note_text, date_str)
    print("\n--- 生成された要約 ---\n" + summary + "\n----------------------\n")

    post_to_discord(summary)
    print("Discordへの投稿が完了しました！")