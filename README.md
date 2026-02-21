# Discord Hook & MCP for Claude Code

お出かけ中でもスマホからClaude Codeのbash/edit/writeを承認できる拡張機能。

**Hook** — ツール実行前にDiscordで承認を求める（リモートモード時のみ）  
**MCP Server** — Claudeから通知・質問をDiscordに送信

## セットアップ

### 1. Discord Bot を作る

1. [Discord Developer Portal](https://discord.com/developers/applications) でアプリ作成
2. Bot タブ → Token取得
3. **MESSAGE CONTENT INTENT** を ON
4. OAuth2 → URL Generator → `bot` スコープ + `Send Messages` / `Read Message History` 権限で招待

### 2. インストール

```bash
git clone https://github.com/reopon/discord-hook-release.git
cd discord-hook-release
cp .env.example .env
# .env を編集して BOT_TOKEN と CHANNEL_ID を設定
bash install.sh
```

これだけ。Hook・MCP Server・依存関係すべて自動で配置される。

## 使い方

### リモートモード ON/OFF

```bash
# お出かけ前
touch ~/.claude/hooks/discord-enabled

# 帰宅後
rm ~/.claude/hooks/discord-enabled
```

ON にすると、Claudeがbash/edit/writeを実行するたびにDiscordに確認が飛ぶ。

```
🤖 Claude Code 実行確認 [C12345]
🔧 ツール: Bash
💻 `rm -rf /tmp/test`

💬 C12345: allow または C12345: deny
```

`permissions.allow` に登録済みの操作は確認なしで通る。

### MCP ツール

Claudeに話しかけるだけで使える：

| ツール | 用途 |
|--------|------|
| `notify` | 通知送信 |
| `ask` | 質問して回答待ち |
| `read_messages` | メッセージ読み取り |
| `notify_error` | エラー通知（@here付き） |
| `notify_complete` | 完了通知 |
| `status` | 接続確認 |

例：「Discordで『Phase 1完了！』って通知して」

## トラブルシューティング

```bash
# Hook のログ確認
tail -f ~/.claude/hooks/discord-hook.log

# MCP の動作確認
claude mcp list
```

## ファイル構成

```
discord-hook-release/
├── install.sh                          # インストーラ
├── .env.example                        # 設定テンプレート
├── .claude/hooks/discord-confirm.py    # Hook本体（REST API）
└── mcp-servers/discord/
    ├── server.py                       # MCP Server本体
    └── requirements.txt
```

## License

MIT
