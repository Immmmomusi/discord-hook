#!/usr/bin/env python3
"""
🐙 Discord MCP Server
汎用的なDiscord連携をClaude Codeで実現
"""

from fastmcp import FastMCP
import discord
import asyncio
from datetime import datetime
from typing import Optional, List
import os
import time

# 環境変数から設定読み込み
DISCORD_BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN", "")
DISCORD_CHANNEL_ID = int(os.getenv("DISCORD_CHANNEL_ID", "0"))

# MCP Server 初期化
mcp = FastMCP("Discord 🐙")

# Discord Bot設定
intents = discord.Intents.default()
intents.message_content = True
intents.guilds = True
intents.members = True
bot = discord.Client(intents=intents)

# 質問待ちリスト（ID -> {status, question, answer, created_at}）
pending_questions = {}

# Bot起動フラグ
bot_ready = False

@bot.event
async def on_ready():
    global bot_ready
    bot_ready = True
    print(f'🐙 Discord Bot ready: {bot.user}')
    print(f'📡 Connected to {len(bot.guilds)} servers')

@bot.event
async def on_message(message):
    """Discordからの返信を監視"""
    if message.author == bot.user:
        return
    
    # "Qxxx: 答え" 形式を検出
    content = message.content.strip()
    
    # パターン1: "Q123: 答え"
    if content.startswith("Q") and ":" in content:
        try:
            parts = content.split(":", 1)
            question_id = parts[0].strip()
            answer = parts[1].strip()
            
            if question_id in pending_questions:
                pending_questions[question_id]["answer"] = answer
                pending_questions[question_id]["status"] = "answered"
                pending_questions[question_id]["answered_at"] = datetime.now()
                await message.add_reaction("✅")
                print(f"✅ 回答受信: {question_id}")
        except Exception as e:
            print(f"⚠️ メッセージ解析エラー: {e}")

bot_loop = None

# Bot を別スレッドで起動
def start_bot():
    """Botを起動（ブロッキング）"""
    global bot_loop
    if not DISCORD_BOT_TOKEN:
        print("⚠️ DISCORD_BOT_TOKEN が設定されていません")
        return
    bot_loop = asyncio.new_event_loop()
    asyncio.set_event_loop(bot_loop)
    bot_loop.run_until_complete(bot.start(DISCORD_BOT_TOKEN))

import threading
bot_thread = threading.Thread(target=start_bot, daemon=True)
bot_thread.start()

# Bot起動待ち
print("🐙 Discord Bot 起動中...")
for i in range(30):  # 30秒待つ
    if bot_ready:
        break
    time.sleep(1)

if not bot_ready:
    print("⚠️ Discord Botの起動に時間がかかっています")

# ========================================
# Helper Functions
# ========================================

def get_channel():
    """デフォルトチャンネルを取得"""
    if not bot_ready:
        return None
    return bot.get_channel(DISCORD_CHANNEL_ID)

def create_embed(title: str, description: str, color: int, emoji: str = "🐙") -> discord.Embed:
    """Embed作成ヘルパー"""
    embed = discord.Embed(
        title=f"{emoji} {title}",
        description=description,
        color=color,
        timestamp=datetime.utcnow()
    )
    embed.set_footer(text="Powered by 🐙")
    return embed

# ========================================
# MCP Tools
# ========================================

@mcp.tool()
def notify(
    message: str,
    title: str = "Claude Code",
    color: str = "blue",
    mention: bool = False
) -> str:
    """
    Discordに通知を送信する 🐙
    
    Args:
        message: 通知メッセージ
        title: タイトル（デフォルト: Claude Code）
        color: 色（blue/green/red/yellow/purple）
        mention: @here メンションを付けるか（デフォルト: False）
    
    Returns:
        送信結果
    """
    if not bot_ready:
        return "❌ Discord Botが起動していません"
    
    # 色マッピング
    color_map = {
        "blue": 0x5865F2,      # Discord Blue
        "green": 0x57F287,     # Green
        "red": 0xED4245,       # Red
        "yellow": 0xFEE75C,    # Yellow
        "purple": 0x9B59B6,    # Purple
        "orange": 0xE67E22,    # Orange
        "gray": 0x95A5A6,      # Gray
    }
    color_code = color_map.get(color.lower(), 0x5865F2)
    
    async def _send():
        try:
            channel = get_channel()
            if not channel:
                return "❌ チャンネルが見つかりません"
            
            embed = create_embed(title, message, color_code)
            
            mention_text = "@here " if mention else ""
            await channel.send(content=mention_text, embed=embed)
            
            return "✅ 通知送信完了 🐙"
        
        except Exception as e:
            return f"❌ エラー: {str(e)}"
    
    # bot_loopで実行
    if bot_loop and bot_loop.is_running():
        future = asyncio.run_coroutine_threadsafe(_send(), bot_loop)
        return future.result(timeout=10)
    else:
        return "❌ Bot イベントループが動いていません"

@mcp.tool()
def ask(
    question: str,
    context: Optional[str] = None,
    timeout: int = 600
) -> dict:
    """
    Discordで質問して回答を待つ 🐙
    
    Args:
        question: 質問内容
        context: 追加情報（コードやエラーメッセージなど）
        timeout: タイムアウト秒数（デフォルト: 600秒 = 10分）
    
    Returns:
        {"status": "answered"/"timeout"/"error", "answer": "回答内容", "question_id": "Q123"}
    """
    if not bot_ready:
        return {"status": "error", "answer": "Discord Botが起動していません"}
    
    async def _ask():
        # ユニークなID生成
        question_id = f"Q{int(datetime.now().timestamp() * 1000) % 100000}"
        
        # 質問リストに追加
        pending_questions[question_id] = {
            "status": "waiting",
            "question": question,
            "answer": None,
            "created_at": datetime.now(),
            "answered_at": None
        }
        
        try:
            channel = get_channel()
            if not channel:
                del pending_questions[question_id]
                return {"status": "error", "answer": "チャンネルが見つかりません"}
            
            # Embed作成
            embed = discord.Embed(
                title=f"🤔 Claude からの質問 [{question_id}]",
                description=question,
                color=0xFEE75C,
                timestamp=datetime.utcnow()
            )
            
            if context:
                context_short = context[:1000] + "..." if len(context) > 1000 else context
                embed.add_field(
                    name="📋 追加情報",
                    value=f"```\n{context_short}\n```",
                    inline=False
                )
            
            embed.add_field(
                name="💬 返信方法",
                value=f"`{question_id}: ここに答え` の形式で返信してください",
                inline=False
            )
            
            embed.set_footer(text="🐙 Powered by Discord MCP")
            
            await channel.send("@here", embed=embed)
            print(f"🤔 質問送信: {question_id}")
            
            # タイムアウトまで待機
            for i in range(timeout):
                await asyncio.sleep(1)
                
                if pending_questions[question_id]["status"] == "answered":
                    answer = pending_questions[question_id]["answer"]
                    del pending_questions[question_id]
                    
                    print(f"✅ 回答受信: {question_id} ({i+1}秒)")
                    return {
                        "status": "answered",
                        "question_id": question_id,
                        "answer": answer,
                        "wait_time_seconds": i + 1
                    }
            
            # タイムアウト
            del pending_questions[question_id]
            print(f"⏱️ タイムアウト: {question_id}")
            return {
                "status": "timeout",
                "question_id": question_id,
                "answer": None,
                "wait_time_seconds": timeout
            }
        
        except Exception as e:
            if question_id in pending_questions:
                del pending_questions[question_id]
            return {
                "status": "error",
                "question_id": question_id,
                "answer": str(e)
            }
    
    # bot_loopで実行
    if bot_loop and bot_loop.is_running():
        future = asyncio.run_coroutine_threadsafe(_ask(), bot_loop)
        return future.result(timeout=timeout + 5)
    else:
        return {"status": "error", "answer": "Bot イベントループが動いていません"}

@mcp.tool()
async def read_messages(
    limit: int = 10,
    channel_id: Optional[int] = None
) -> List[dict]:
    """
    Discordチャンネルの最近のメッセージを読み取る 🐙
    
    Args:
        limit: 取得するメッセージ数（1-100、デフォルト: 10）
        channel_id: チャンネルID（省略時はデフォルトチャンネル）
    
    Returns:
        メッセージリスト [{"author": "username", "content": "...", "timestamp": "..."}]
    """
    if not bot_ready:
        return [{"error": "Discord Botが起動していません"}]
    
    # limit制限
    limit = max(1, min(limit, 100))
    
    try:
        if channel_id:
            channel = bot.get_channel(channel_id)
        else:
            channel = get_channel()
        
        if not channel:
            return [{"error": "チャンネルが見つかりません"}]
        
        messages = []
        async for msg in channel.history(limit=limit):
            messages.append({
                "author": str(msg.author),
                "content": msg.content,
                "timestamp": msg.created_at.isoformat(),
                "id": str(msg.id)
            })
        
        return messages
    
    except Exception as e:
        return [{"error": str(e)}]

@mcp.tool()
async def list_channels() -> List[dict]:
    """
    Botがアクセスできるチャンネル一覧を取得 🐙
    
    Returns:
        チャンネルリスト [{"name": "general", "id": "123", "type": "text"}]
    """
    if not bot_ready:
        return [{"error": "Discord Botが起動していません"}]
    
    try:
        channels = []
        for guild in bot.guilds:
            for channel in guild.channels:
                if isinstance(channel, discord.TextChannel):
                    channels.append({
                        "server": guild.name,
                        "name": channel.name,
                        "id": str(channel.id),
                        "type": "text",
                        "category": channel.category.name if channel.category else None
                    })
        
        return channels
    
    except Exception as e:
        return [{"error": str(e)}]

@mcp.tool()
async def notify_error(
    error_message: str,
    traceback: Optional[str] = None,
    context: Optional[str] = None
) -> str:
    """
    エラーをDiscordに通知（@here付き） 🐙
    
    Args:
        error_message: エラーメッセージ
        traceback: トレースバック（オプション）
        context: エラー発生時の状況（オプション）
    
    Returns:
        送信結果
    """
    if not bot_ready:
        return "❌ Discord Botが起動していません"
    
    try:
        channel = get_channel()
        if not channel:
            return "❌ チャンネルが見つかりません"
        
        embed = discord.Embed(
            title="🚨 エラー発生",
            description=error_message,
            color=0xED4245,  # Red
            timestamp=datetime.utcnow()
        )
        
        if context:
            embed.add_field(name="📍 状況", value=context, inline=False)
        
        if traceback:
            # 長いtracebackは切り詰め
            tb_short = traceback[:1000] + "..." if len(traceback) > 1000 else traceback
            embed.add_field(
                name="🔍 トレースバック",
                value=f"```\n{tb_short}\n```",
                inline=False
            )
        
        embed.set_footer(text="🐙 Powered by Discord MCP")
        
        await channel.send("@here", embed=embed)
        
        return "✅ エラー通知送信完了 🐙"
    
    except Exception as e:
        return f"❌ エラー: {str(e)}"

@mcp.tool()
async def notify_complete(
    phase: str,
    details: str,
    duration: Optional[str] = None,
    stats: Optional[dict] = None
) -> str:
    """
    タスク・Phase完了をDiscordに通知 🐙
    
    Args:
        phase: Phase名（例: "Phase 0", "データ収集タスク"）
        details: 詳細説明
        duration: 所要時間（オプション、例: "2時間30分"）
        stats: 統計情報（オプション、例: {"files": 10, "tests": 50}）
    
    Returns:
        送信結果
    """
    if not bot_ready:
        return "❌ Discord Botが起動していません"
    
    try:
        channel = get_channel()
        if not channel:
            return "❌ チャンネルが見つかりません"
        
        embed = discord.Embed(
            title=f"✅ {phase} 完了",
            description=details,
            color=0x57F287,  # Green
            timestamp=datetime.utcnow()
        )
        
        if duration:
            embed.add_field(name="⏱️ 所要時間", value=duration, inline=True)
        
        if stats:
            stats_text = "\n".join([f"• {k}: {v}" for k, v in stats.items()])
            embed.add_field(name="📊 統計", value=stats_text, inline=False)
        
        embed.set_footer(text="🐙 Powered by Discord MCP")
        
        await channel.send("@here", embed=embed)
        
        return "✅ 完了通知送信完了 🐙"
    
    except Exception as e:
        return f"❌ エラー: {str(e)}"

@mcp.tool()
async def status() -> dict:
    """
    Discord MCP Server のステータスを確認 🐙
    
    Returns:
        ステータス情報
    """
    return {
        "bot_ready": bot_ready,
        "bot_name": str(bot.user) if bot_ready else None,
        "servers": len(bot.guilds) if bot_ready else 0,
        "pending_questions": len(pending_questions),
        "default_channel_id": DISCORD_CHANNEL_ID
    }

# ========================================
# Server 起動
# ========================================

if __name__ == "__main__":
    print("=" * 50)
    print("🐙 Discord MCP Server")
    print("=" * 50)
    print()
    print("📝 利用可能なツール:")
    print("  🔔 notify - 通知送信")
    print("  🤔 ask - 質問して回答を待つ")
    print("  📖 read_messages - メッセージ読み取り")
    print("  📋 list_channels - チャンネル一覧")
    print("  🚨 notify_error - エラー通知")
    print("  ✅ notify_complete - 完了通知")
    print("  📊 status - ステータス確認")
    print()
    print("🐙 Powered by 🐙")
    print("=" * 50)
    
    mcp.run()

