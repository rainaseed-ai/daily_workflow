import re

# ★ 書いてあってもDiscordまとめには載せない見出し（絵文字なしで書く）
IGNORE_HEADINGS = [
    "明日やること",
    "研究の種",
    "記事ネタ",
]

def remove_emojis(text: str) -> str:
    """テキスト内のUnicode絵文字と異体字セレクタを除去する（日本語は残す）"""
    emoji_pattern = re.compile(
        "["
        "\U0001F1E0-\U0001F1FF"  # 国旗
        "\U0001F300-\U0001F5FF"  # 記号・絵文字（📅, 📌, 🔬 など）
        "\U0001F600-\U0001F64F"  # 顔文字
        "\U0001F680-\U0001F6FF"  # 乗り物・地図記号
        "\U0001F700-\U0001F77F"
        "\U0001F780-\U0001F7FF"
        "\U0001F800-\U0001F8FF"
        "\U0001F900-\U0001F9FF"  # 補助絵文字
        "\U0001FA00-\U0001FA6F"
        "\U0001FA70-\U0001FAFF"  # 拡張絵文字（🌱 など）
        "\U00002600-\U000027BF"  # 装飾記号（⚠️, ✍️ など）
        "\uFE0F"                 # 異体字セレクタ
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
        # フッターの区切り線が出たら終了（リンク群を除外）
        if line.strip() == "---":
            break
        # H1見出し（"# " で始まり、"##" ではない行）を検出
        if line.startswith("# ") and not line.startswith("##"):
            save_if_valid(current_heading, current_lines)
            current_heading = line[2:].strip()
            current_lines = []
        else:
            current_lines.append(line)

    save_if_valid(current_heading, current_lines)
    return "\n\n".join(sections)

# --- 動作テスト用ダミーデータ ---
sample_note = """
# 📅 今日やったこと
- Pythonの環境構築とテスト

# 📚 学んだこと
- 正規表現で絵文字を消せる

# 💡 今日のひらめき

# 📌なんでもメモ
- 

# ⚠️ ハマったこと
- ターミナルの出し方に少し迷った

# 🎯 明日やること
- DiscordのWebhookを繋ぐ
---
### リンク群
- [[Python]]
"""

if __name__ == "__main__":
    result = extract_valid_sections(sample_note, IGNORE_HEADINGS)
    print("=== AIに渡されるテキスト ===")
    print(result)