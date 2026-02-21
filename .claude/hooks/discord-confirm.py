#!/usr/bin/env python3
"""
Claude Code Tool Call Hook - Discord経由確認（REST API版）
discord.pyを使わず、REST APIで直接通信することでMCP Botとの競合を回避する
"""
import sys
import json
import os
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

LOG_FILE = Path.home() / ".claude" / "hooks" / "discord-hook.log"

def hook_output(decision, reason=""):
    """Claude Code が認識するhook出力フォーマットを生成"""
    return json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,  # "allow" / "deny" / "ask"
            "permissionDecisionReason": reason
        }
    })

def log(msg):
    """デバッグログ"""
    try:
        with open(LOG_FILE, "a") as f:
            f.write(f"[{datetime.now()}] {msg}\n")
    except Exception:
        pass

def load_discord_config():
    """settings.jsonからDiscord設定を読み込む"""
    settings_path = Path.home() / ".claude" / "settings.json"
    try:
        with open(settings_path, "r") as f:
            settings = json.load(f)
            discord_config = settings.get("mcpServers", {}).get("discord", {})
            env = discord_config.get("env", {})
            return {
                "token": env.get("DISCORD_BOT_TOKEN", ""),
                "channel_id": env.get("DISCORD_CHANNEL_ID", "")
            }
    except Exception:
        return {"token": "", "channel_id": ""}

def check_permissions_allow(tool_name, tool_params):
    """permissions.allowにマッチするかチェック"""
    import os
    import re

    # カレントディレクトリから settings.local.json を探す
    cwd = Path(os.getcwd())
    settings_path = cwd / ".claude" / "settings.local.json"

    if not settings_path.exists():
        log(f"No settings.local.json found at {settings_path}")
        return False

    try:
        with open(settings_path, "r") as f:
            settings = json.load(f)
            allow_list = settings.get("permissions", {}).get("allow", [])

        log(f"Checking permissions.allow: {len(allow_list)} patterns")

        # Bashコマンドのマッチング判定
        if tool_name == "Bash":
            command = tool_params.get("command", "")
            log(f"Checking Bash command: {command[:100]}")

            for pattern in allow_list:
                # "Bash(command:description)" 形式をパース
                if pattern.startswith("Bash("):
                    # Bash(command:*) の command 部分を抽出
                    match = re.match(r'Bash\(([^:]+):', pattern)
                    if match:
                        allowed_cmd = match.group(1)
                        # ワイルドカード * を正規表現に変換
                        regex_pattern = re.escape(allowed_cmd).replace(r'\*', '.*')
                        if re.match(f"^{regex_pattern}", command):
                            log(f"✓ Matched pattern: {pattern}")
                            return True

        log(f"✗ No matching pattern found")
        return False

    except Exception as e:
        log(f"Error checking permissions: {e}")
        return False

def discord_api(method, endpoint, token, data=None):
    """Discord REST APIを呼び出す"""
    url = f"https://discord.com/api/v10{endpoint}"
    headers = {
        "Authorization": f"Bot {token}",
        "Content-Type": "application/json",
        "User-Agent": "ClaudeCodeHook/1.0"
    }
    body = json.dumps(data).encode("utf-8") if data else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8") if e.fp else ""
        log(f"API error: {e.code} {error_body[:200]}")
        return None
    except Exception as e:
        log(f"API request failed: {e}")
        return None

def send_confirmation_message(channel_id, token, question_id, tool_name, tool_params):
    """確認メッセージをEmbed付きで送信"""
    # ツール詳細を作成
    fields = []
    if tool_name == "Bash":
        cmd = tool_params.get("command", "")
        desc = tool_params.get("description", "")
        display = f"```bash\n{cmd[:500]}\n```"
        if desc:
            display = f"{desc}\n{display}"
        fields.append({"name": "\U0001f4bb \u5b9f\u884c\u30b3\u30de\u30f3\u30c9", "value": display, "inline": False})
    elif tool_name in ["Edit", "Write"]:
        path = tool_params.get("file_path", "")
        fields.append({"name": "\U0001f4dd \u5bfe\u8c61\u30d5\u30a1\u30a4\u30eb", "value": f"`{path}`", "inline": False})
    elif tool_name in ["TaskCreate", "TaskUpdate"]:
        subject = tool_params.get("subject", tool_params.get("taskId", ""))
        fields.append({"name": "\U0001f4cb \u30bf\u30b9\u30af", "value": f"`{subject}`", "inline": False})

    fields.append({
        "name": "\U0001f4ac \u8fd4\u4fe1\u65b9\u6cd5",
        "value": f"`{question_id}: allow` \u307e\u305f\u306f `{question_id}: deny`",
        "inline": False
    })

    embed = {
        "title": f"\U0001f916 Claude Code \u5b9f\u884c\u78ba\u8a8d [{question_id}]",
        "description": f"**{tool_name}** \u30c4\u30fc\u30eb\u3092\u5b9f\u884c\u3057\u3088\u3046\u3068\u3057\u3066\u3044\u307e\u3059\u3002",
        "color": 0xFEE75C,
        "fields": fields,
        "footer": {"text": "\U0001f419 Timeout: 30\u5206"},
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

    data = {
        "content": "@everyone",
        "embeds": [embed]
    }

    result = discord_api("POST", f"/channels/{channel_id}/messages", token, data)
    return result

def poll_for_response(channel_id, token, question_id, timeout=1800):
    """チャンネルをポーリングして返答を待つ"""
    start_time = time.time()
    last_check_id = None

    while time.time() - start_time < timeout:
        time.sleep(60)  # 1分間隔でポーリング

        # 最新メッセージを取得
        endpoint = f"/channels/{channel_id}/messages?limit=10"
        messages = discord_api("GET", endpoint, token)

        if not messages:
            continue

        for msg in messages:
            # Bot自身のメッセージはスキップ
            if msg.get("author", {}).get("bot", False):
                continue

            content = msg.get("content", "").strip()

            # "Cxxx: allow/deny" 形式を検出
            if content.startswith(question_id):
                parts = content.split(":", 1)
                if len(parts) == 2:
                    answer = parts[1].strip().lower()

                    if answer in ["allow", "ok", "yes", "\u8a31\u53ef"]:
                        # リアクション追加
                        discord_api(
                            "PUT",
                            f"/channels/{channel_id}/messages/{msg['id']}/reactions/%E2%9C%85/@me",
                            token
                        )
                        return {"allow": True, "answer": answer}
                    elif answer in ["deny", "no", "\u62d2\u5426"]:
                        discord_api(
                            "PUT",
                            f"/channels/{channel_id}/messages/{msg['id']}/reactions/%E2%9D%8C/@me",
                            token
                        )
                        return {"allow": False, "answer": answer, "message": "User denied via Discord"}

    # タイムアウト → 安全のため拒否
    return {"allow": False, "answer": "timeout", "message": "Timeout - no response from Discord"}

def main():
    # スクリプト起動を即座にログ
    log("=== Hook script started ===")

    config = load_discord_config()
    bot_token = config["token"]
    channel_id = config["channel_id"]

    # 設定チェック
    if not bot_token or not channel_id:
        log("No Discord config found, allowing")
        print(hook_output("allow", "No Discord config"))
        sys.exit(0)

    # リモートモードチェック（フラグファイルの存在確認）
    flag_file = Path.home() / ".claude" / "hooks" / "discord-enabled"
    if not flag_file.exists():
        log("Remote mode disabled (flag file not found), allowing")
        print(hook_output("allow", "Local mode"))
        sys.exit(0)

    log("Remote mode ENABLED - Discord confirmation required")

    # 標準入力からツール情報を取得
    try:
        hook_data = json.loads(sys.stdin.read())
        log(f"Hook data received: tool={hook_data.get('tool_name', '?')}")
    except Exception as e:
        log(f"Parse error: {e}")
        print(hook_output("allow", "Parse error"))
        sys.exit(0)

    tool_name = hook_data.get("tool_name", "unknown")
    tool_params = hook_data.get("tool_input", {})

    log(f"Tool: {tool_name}, Params: {json.dumps(tool_params, ensure_ascii=False)[:200]}")

    # permissions.allow チェック（許可済み操作は即座に allow）
    if check_permissions_allow(tool_name, tool_params):
        log("✓ Matched permissions.allow, allowing immediately")
        print(hook_output("allow", "Permitted by permissions.allow"))
        sys.exit(0)

    # 確認が必要なツールかチェック
    risky_tools = ["Bash", "Edit", "Write", "TaskUpdate", "TaskCreate"]
    if tool_name not in risky_tools:
        log(f"Safe tool {tool_name}, allowing")
        print(hook_output("allow", f"Safe tool: {tool_name}"))
        sys.exit(0)

    # 質問IDを生成
    question_id = f"C{int(datetime.now().timestamp() * 1000) % 100000}"
    log(f"Sending confirmation [{question_id}] for {tool_name}")

    # Discord REST APIでメッセージ送信
    send_result = send_confirmation_message(channel_id, bot_token, question_id, tool_name, tool_params)

    if not send_result:
        log("Failed to send Discord message, allowing by default")
        print(hook_output("allow", "Discord send failed"))
        sys.exit(0)

    log(f"Message sent, polling for response...")

    # 返答をポーリング
    result = poll_for_response(channel_id, bot_token, question_id, timeout=120)
    log(f"Result: {json.dumps(result)}")

    # Claude Code形式で結果を出力（exit code は常に 0）
    if result.get("allow", True):
        reason = result.get("answer", "approved")
        print(hook_output("allow", f"Discord: {reason}"), flush=True)
    else:
        reason = result.get("message", "denied")
        print(hook_output("deny", f"Discord: {reason}"), flush=True)

    sys.exit(0)

if __name__ == "__main__":
    main()
