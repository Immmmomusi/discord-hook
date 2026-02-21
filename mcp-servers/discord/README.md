# Discord MCP Server

Claude CodeからDiscordを操作するMCPサーバー。  
セットアップはルートの[README](../../README.md)を参照。

## ツール詳細

### notify
通知メッセージを送信する。

| パラメータ | 型 | 説明 |
|-----------|------|------|
| message | str | 送信するメッセージ |
| channel_id | str? | 送信先（省略でデフォルトチャンネル） |

### ask
質問を送信してユーザーの回答を待つ。

| パラメータ | 型 | 説明 |
|-----------|------|------|
| question | str | 質問内容 |
| timeout | int? | タイムアウト秒数（デフォルト120） |

### read_messages
チャンネルの最新メッセージを取得する。

| パラメータ | 型 | 説明 |
|-----------|------|------|
| limit | int? | 取得件数（デフォルト10） |
| channel_id | str? | 対象チャンネル |

### notify_error
@here メンション付きでエラーを通知する。

| パラメータ | 型 | 説明 |
|-----------|------|------|
| error_message | str | エラー内容 |
| context | str? | 発生箇所・コンテキスト |

### notify_complete
完了通知を送信する。

| パラメータ | 型 | 説明 |
|-----------|------|------|
| summary | str | 完了サマリー |
| stats | dict? | 統計情報 |

### status
MCP Serverの接続状態を確認する。パラメータなし。

## 技術メモ

- Hook側はREST APIのみ使用（discord.pyのWebSocketと競合しない設計）
- MCP Server側がdiscord.pyのBotを起動し、Hook側はHTTPリクエストでポーリング
- ポーリング間隔: 1分、タイムアウト: 30分
