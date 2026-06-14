import discord
import os
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

# ============================================================
# CONFIGURATION - Read token from environment variable
# ============================================================
BOT_TOKEN = os.environ.get('BOT_TOKEN')

if not BOT_TOKEN:
    print("❌ BOT_TOKEN environment variable not set!")
    print("Please set it using: export BOT_TOKEN='your_token_here'")
    exit(1)

YOUR_SERVER_NAME = "NexelMC"
OTHER_SERVER_NAME = "NexelSMP Universe"

# Announcement channels
YOUR_ANNOUNCE_CHANNEL_ID = 1440291687418298368
OTHER_ANNOUNCE_CHANNEL_ID = 1463143045041225749

# Cross-chat channels
YOUR_CROSS_CHAT_ID = 1514971051417796648
OTHER_CROSS_CHAT_ID = 1514972555159666708

# ============================================================
# HEALTH CHECK HTTP SERVER (for platform health probes)
# ============================================================
class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")

    def log_message(self, format, *args):
        pass  # suppress request logs

def run_health_server():
    server = HTTPServer(("0.0.0.0", 8000), HealthHandler)
    server.serve_forever()

threading.Thread(target=run_health_server, daemon=True).start()

# ============================================================
# BOT SETUP
# ============================================================
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = discord.Client(intents=intents)

@bot.event
async def on_ready():
    print(f"✅ Bridge online as {bot.user}")
    print(f"📡 In {len(bot.guilds)} server(s)")
    print("\n💬 Cross-chat: #cross-chat-nexelsmp ↔ #nexelmc-cross-chat")
    print("📢 Announcements: both directions\n")

@bot.event
async def on_message(message):
    if message.author.bot:
        return
    
    try:
        # Your cross-chat → Other cross-chat
        if message.channel.id == YOUR_CROSS_CHAT_ID:
            target = bot.get_channel(OTHER_CROSS_CHAT_ID)
            if target:
                content = message.content if message.content else "📎 Attachment"
                await target.send(f"**[{YOUR_SERVER_NAME}]** {message.author.display_name}: {content}")
                print(f"💬 Sent: {content[:40]}...")
        
        # Other cross-chat → Your cross-chat
        elif message.channel.id == OTHER_CROSS_CHAT_ID:
            target = bot.get_channel(YOUR_CROSS_CHAT_ID)
            if target:
                content = message.content if message.content else "📎 Attachment"
                await target.send(f"**[{OTHER_SERVER_NAME}]** {message.author.display_name}: {content}")
                print(f"💬 Received: {content[:40]}...")
        
        # Your announcements → Other announcements
        elif message.channel.id == YOUR_ANNOUNCE_CHANNEL_ID:
            target = bot.get_channel(OTHER_ANNOUNCE_CHANNEL_ID)
            if target:
                await target.send(f"📢 **{message.author.display_name}** (from {YOUR_SERVER_NAME}):\n{message.content}")
                print(f"📢 Sent announcement")
        
        # Other announcements → Your announcements
        elif message.channel.id == OTHER_ANNOUNCE_CHANNEL_ID:
            target = bot.get_channel(YOUR_ANNOUNCE_CHANNEL_ID)
            if target:
                await target.send(f"📢 **{message.author.display_name}** (from {OTHER_SERVER_NAME}):\n{message.content}")
                print(f"📢 Received announcement")
    
    except Exception as e:
        print(f"❌ Error: {e}")

bot.run(BOT_TOKEN)
