#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "🐙 Discord Hook & MCP for Claude Code - Installer"
echo ""

# --- .env チェック ---
if [ ! -f "$SCRIPT_DIR/.env" ]; then
  echo "❌ .env が見つかりません"
  echo "   cp .env.example .env して BOT_TOKEN と CHANNEL_ID を設定してください"
  exit 1
fi

source "$SCRIPT_DIR/.env"

if [ -z "$DISCORD_BOT_TOKEN" ] || [ "$DISCORD_BOT_TOKEN" = "your-bot-token-here" ]; then
  echo "❌ DISCORD_BOT_TOKEN が未設定です (.env を編集してください)"
  exit 1
fi

if [ -z "$DISCORD_CHANNEL_ID" ] || [ "$DISCORD_CHANNEL_ID" = "your-channel-id-here" ]; then
  echo "❌ DISCORD_CHANNEL_ID が未設定です (.env を編集してください)"
  exit 1
fi

echo "✅ .env 読み込み完了"

# --- MCP Server 配置 ---
MCP_DIR="$HOME/mcp-servers/discord"
mkdir -p "$MCP_DIR"
cp "$SCRIPT_DIR/mcp-servers/discord/server.py" "$MCP_DIR/"
cp "$SCRIPT_DIR/mcp-servers/discord/requirements.txt" "$MCP_DIR/"
echo "✅ MCP Server → $MCP_DIR"

# --- Hook 配置 ---
HOOK_DIR="$HOME/.claude/hooks"
mkdir -p "$HOOK_DIR"
cp "$SCRIPT_DIR/.claude/hooks/discord-confirm.py" "$HOOK_DIR/"
chmod +x "$HOOK_DIR/discord-confirm.py"
echo "✅ Hook → $HOOK_DIR"

# --- 依存関係 ---
echo ""
echo "📦 依存関係インストール中..."
pip install fastmcp "discord.py>=2.3.0" --break-system-packages -q 2>/dev/null \
  || pip install fastmcp "discord.py>=2.3.0" -q
echo "✅ 依存関係インストール完了"

# --- Claude Code に MCP 登録 ---
echo ""
echo "🔧 Claude Code に MCP Server を登録中..."
claude mcp add discord -s user \
  -e DISCORD_BOT_TOKEN="$DISCORD_BOT_TOKEN" \
  -e DISCORD_CHANNEL_ID="$DISCORD_CHANNEL_ID" \
  -- python3 "$MCP_DIR/server.py"
echo "✅ MCP Server 登録完了"

# --- settings.json に Hook 追加 ---
SETTINGS_FILE="$HOME/.claude/settings.json"

# settings.json が無ければ作成
if [ ! -f "$SETTINGS_FILE" ]; then
  echo '{}' > "$SETTINGS_FILE"
fi

# hooks 設定を追加（python でマージ）
python3 -c "
import json
with open('$SETTINGS_FILE', 'r') as f:
    settings = json.load(f)

hook_entry = {
    'matcher': 'Bash|Edit|Write|MultiEdit',
    'hooks': [{
        'type': 'command',
        'command': 'python3 ~/.claude/hooks/discord-confirm.py'
    }]
}

hooks = settings.get('hooks', {})
pre_tool = hooks.get('PreToolUse', [])

# 既存の discord-confirm hook があれば上書き
pre_tool = [h for h in pre_tool if 'discord-confirm' not in json.dumps(h)]
pre_tool.append(hook_entry)

hooks['PreToolUse'] = pre_tool
settings['hooks'] = hooks

with open('$SETTINGS_FILE', 'w') as f:
    json.dump(settings, f, indent=2)
"
echo "✅ Hook 設定追加完了"

# --- 完了 ---
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "🎉 インストール完了！"
echo ""
echo "  リモートモード ON:  touch ~/.claude/hooks/discord-enabled"
echo "  リモートモード OFF: rm ~/.claude/hooks/discord-enabled"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
