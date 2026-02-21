import os
import certifi

# Fix SSL Certificate Error - MUST be done before importing discord/aiohttp
os.environ["SSL_CERT_FILE"] = certifi.where()
print(f"Using SSL Cert File: {os.environ['SSL_CERT_FILE']}")

import discord
from discord.ext import commands, tasks
from discord import app_commands
import aiosqlite
import random
import datetime
from dotenv import load_dotenv
import asyncio
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import io


load_dotenv()

TOKEN = os.getenv('DISCORD_TOKEN')
GUILD_ID = os.getenv('GUILD_ID') 

# Database Setup
DB_NAME = os.getenv('DB_NAME', 'economy.db')

# --- Card Emojis Configuration ---
# Replace the values with your custom emoji IDs after uploading images.
# Example: '2S': '<:2S:123456789>'
CARD_EMOJIS = {
    '2C': '<:2C:1474412863664820316>', '3C': '<:3C:1474412868886728816>', '4C': '<:4C:1474412874754691249>', '5C': '<:5C:1474412881000005654>', '6C': '<:6C:1474412887652171968>', '7C': '<:7C:1474412894312464444>', '8C': '<:8C:1474412900700651530>', '9C': '<:9C:1474412907017277533>', '10C': '<:10C:1474412912498966629>', 'JC': '<:JC:1474412926658941030>', 'QC': '<:QC:1474412939065819281>', 'KC': '<:KC:1474412933386731551>', 'AC': '<:AC:1474412919180496916>',
    '2D': '<:2D:1474412865380417792>', '3D': '<:3D:1474412870950457385>', '4D': '<:4D:1474412875748741274>', '5D': '<:5D:1474412882946162790>', '6D': '<:6D:1474412889484824746>', '7D': '<:7D:1474412896724455515>', '8D': '<:8D:1474412903015649300>', '9D': '<:9D:1474412908506124394>', '10D': '<:10D:1474412913799463074>', 'JD': '<:JD:1474412928462487643>', 'QD': '<:QD:1474412940659654828>', 'KD': '<:KD:1474412935332888638>', 'AD': '<:AD:1474412922401984742>',
    '2H': '<:2H:1474412866756018197>', '3H': '<:3H:1474412872237846788>', '4H': '<:4H:1474412877434720530>', '5H': '<:5H:1474412884825084069>', '6H': '<:6H:1474412891913588881>', '7H': '<:7H:1474412898225885358>', '8H': '<:8H:1474412904282329252>', '9H': '<:9H:1474412910108213301>', '10H': '<:10H:1474412914948444484>', 'JH': '<:JH:1474412930505117767>', 'QH': '<:QH:1474412942526255215>', 'KH': '<:KH:1474412936482259004>', 'AH': '<:AH:1474412923899351207>',
    '2S': '<:2S:1474412867636953149>', '3S': '<:3S:1474412873529954394>', '4S': '<:4S:1474412879510896680>', '5S': '<:5S:1474412885982838856>', '6S': '<:6S:1474412893176070275>', '7S': '<:7S:1474412899744223232>', '8S': '<:8S:1474412905528164424>', '9S': '<:9S:1474412911286943978>', '10S': '<:10S:1474412916500463638>', 'JS': '<:JS:1474412931704688761>', 'QS': '<:QS:1474412947911737434>', 'KS': '<:KS:1474412938071773408>', 'AS': '<:AS:1474412925358833837>',
    'back': '<:back:1474415926492532897>'
}

def get_card_display(card):
    """Returns the emoji for a card string (e.g. '10H')."""
    # Handle '10' correctly if needed, but our format is '10H'
    return CARD_EMOJIS.get(card, card)

async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                wallet INTEGER DEFAULT 0,
                bank_balance INTEGER DEFAULT 0,
                bank_type TEXT DEFAULT 'Standard',
                credit_score INTEGER DEFAULT 500,
                last_daily TEXT,
                loan_balance INTEGER DEFAULT 0,
                loan_due_date TEXT,
                bank_blacklist INTEGER DEFAULT 0
            )
        """)
        
        # Proper Migration Check: bank_blacklist
        cursor = await db.execute("PRAGMA table_info(users)")
        columns = [row[1] for row in await cursor.fetchall()]
        if 'bank_blacklist' not in columns:
            await db.execute("ALTER TABLE users ADD COLUMN bank_blacklist INTEGER DEFAULT 0")
            print("✅ Database Migrated: Added 'bank_blacklist' to users table.")

        await db.execute("""
            CREATE TABLE IF NOT EXISTS stocks (
                symbol TEXT PRIMARY KEY,
                price INTEGER DEFAULT 100,
                volatility INTEGER DEFAULT 5
            )
        """)
        
        await db.execute("""
            CREATE TABLE IF NOT EXISTS stock_history (
                symbol TEXT,
                price INTEGER,
                timestamp TEXT
            )
        """)
        
        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_stocks (
                user_id INTEGER,
                symbol TEXT,
                amount INTEGER,
                PRIMARY KEY (user_id, symbol)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS guilds (
                name TEXT PRIMARY KEY,
                owner_id INTEGER,
                coins INTEGER DEFAULT 0,
                score INTEGER DEFAULT 0,
                description TEXT,
                badges TEXT DEFAULT ''
            )
        """)

        # Heist & Bounty Tables
        await db.execute("""
            CREATE TABLE IF NOT EXISTS items (
                name TEXT PRIMARY KEY,
                type TEXT,
                cost INTEGER,
                value REAL,
                description TEXT
            )
        """)
        
        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_items (
                user_id INTEGER,
                item_name TEXT,
                amount INTEGER,
                PRIMARY KEY (user_id, item_name)
            )
        """)
        
        await db.execute("""
            CREATE TABLE IF NOT EXISTS bounties (
                target_id INTEGER PRIMARY KEY,
                amount INTEGER,
                issuer_id INTEGER
            )
        """)
        
        await db.execute("""
            CREATE TABLE IF NOT EXISTS cooldowns (
                user_id INTEGER,
                command_name TEXT,
                end_time TEXT,
                PRIMARY KEY (user_id, command_name)
            )
        """)
        
        # Populate Items if empty
        cursor = await db.execute("SELECT count(*) FROM items")
        if (await cursor.fetchone())[0] == 0:
            items_data = [
                ('Lockpick Set', 'Gear', 5000, 3.0, 'Increases heist success chance by 3%'),
                ('Silent Drill', 'Gear', 15000, 5.0, 'Increases heist success chance by 5%'),
                ('Getaway Van', 'Gear', 25000, 5.0, 'Increases heist payout by 5%'),
                ('Insider Tip', 'Consumable', 2000, 5.0, 'One-time +5% success chance'),
                ('Vault Blueprints', 'Consumable', 5000, 8.0, 'One-time +8% success chance, +3% payout'),
                ('False Identity', 'Consumable', 10000, 0.0, 'Prevents automatic bounty on failure'),
                ('Bodyguard', 'Defense', 20000, 10.0, 'Reduces incoming heist success chance by 10%')
            ]
            await db.executemany("INSERT INTO items VALUES (?, ?, ?, ?, ?)", items_data)
            await db.commit()
            print("✅ Database: Populated default items.")
        
        # Additional Items Migration
        new_items = [
            ('Safe Cracker', 'Consumable', 3000, 5.0, 'One-time +5% payout'),
            ('Tracking Gear', 'Gear', 10000, 10.0, '+10 to Bounty Hunter roll'),
            ('Safe House', 'Consumable', 50000, 24.0, 'Use to get 24h immunity from heists')
        ]
        await db.executemany("INSERT OR IGNORE INTO items VALUES (?, ?, ?, ?, ?)", new_items)
        await db.commit()
        
        # Proper Migration Check: badges
        cursor = await db.execute("PRAGMA table_info(guilds)")
        columns = [row[1] for row in await cursor.fetchall()]
        if 'badges' not in columns:
            await db.execute("ALTER TABLE guilds ADD COLUMN badges TEXT DEFAULT ''")
            print("✅ Database Migrated: Added 'badges' to guilds table.")
            
        await db.execute("""
            CREATE TABLE IF NOT EXISTS guild_members (
                guild_name TEXT,
                user_id INTEGER PRIMARY KEY,
                role TEXT DEFAULT 'Member'
            )
        """)
        
        await db.execute("""
            CREATE TABLE IF NOT EXISTS guild_settings (
                guild_id INTEGER PRIMARY KEY,
                stock_channel_id INTEGER
            )
        """)

        # Migration: Add momentum to stocks
        cursor = await db.execute("PRAGMA table_info(stocks)")
        columns = [row[1] for row in await cursor.fetchall()]
        if 'momentum' not in columns:
            await db.execute("ALTER TABLE stocks ADD COLUMN momentum INTEGER DEFAULT 1")
            print("✅ Database Migrated: Added 'momentum' to stocks table.")
        await db.execute("""
            CREATE TABLE IF NOT EXISTS shorts (
                user_id INTEGER,
                symbol TEXT,
                amount INTEGER,
                price_at_short INTEGER,
                PRIMARY KEY (user_id, symbol)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS guild_stocks (
                guild_name TEXT,
                symbol TEXT,
                amount INTEGER,
                PRIMARY KEY (guild_name, symbol)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS limit_orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                symbol TEXT,
                target_price INTEGER,
                amount INTEGER,
                order_type TEXT -- 'buy' or 'sell'
            )
        """)
        # Initialize some default stocks
        # symbol, price, volatility
        default_stocks = [
            ('TECH', 150, 10),
            ('FOOD', 50, 2),
            ('AUTO', 100, 5),
            ('GOLD', 500, 20),
            ('CRYPTO', 1000, 100),
            ('QUANTUM', 3705, 50)
        ]
        for s in default_stocks:
            # Insert if not exists
            await db.execute("INSERT OR IGNORE INTO stocks (symbol, price, volatility) VALUES (?, ?, ?)", s)
        
        await db.commit()

# --- Helper Functions ---
async def get_user(user_id):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        return await cursor.fetchone()

async def get_net_worth(user_id):
    async with aiosqlite.connect(DB_NAME) as db:
        # Liquid assets
        cursor = await db.execute("SELECT wallet, bank_balance FROM users WHERE user_id = ?", (user_id,))
        user = await cursor.fetchone()
        if not user: return 0
        liquid = user[0] + user[1]
        
        # Stock assets
        cursor = await db.execute("""
            SELECT SUM(us.amount * s.price) 
            FROM user_stocks us 
            JOIN stocks s ON us.symbol = s.symbol 
            WHERE us.user_id = ?
        """, (user_id,))
        stock_val = (await cursor.fetchone())[0] or 0
        
        return liquid + stock_val

async def transfer_funds(sender_id: int, receiver_id: int, amount: int) -> bool:
    try:
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute("UPDATE users SET wallet = wallet - ? WHERE user_id = ?", (amount, sender_id))
            await db.execute("UPDATE users SET wallet = wallet + ? WHERE user_id = ?", (amount, receiver_id))
            await db.commit()
        return True
    except aiosqlite.Error:
        return False

async def create_user(user_id):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
        await db.commit()

def parse_amount(amount_str: str, balance: int) -> int:
    """Parses 'all', 'half', or numeric string into an integer amount."""
    if not amount_str:
        return 0
        
    s = amount_str.lower().strip()
    if s == 'all':
        return balance
    elif s == 'half':
        return balance // 2
    
    try:
        val = int(s)
        return val
    except ValueError:
        return 0

# --- COGS ---

class CoreCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(name="register", description="Create an account")
    async def register(self, ctx):
        user = await get_user(ctx.author.id)
        if user:
            await ctx.send("You are already registered!", ephemeral=True)
        else:
            await create_user(ctx.author.id)
            await ctx.send("Account created! You have a Standard bank account.", ephemeral=True)

    @commands.hybrid_command(name="balance", description="Check your wallet and bank balance")
    async def balance(self, ctx):
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)
        
        # user: uid, wallet, bank_bal, bank_type, credit, last_daily, loan, due_date
        credit_score = user[4]
        credit_status = "Good"
        if credit_score < 500: credit_status = "Poor (High Interest)"
        elif credit_score > 700: credit_status = "Excellent (Low Interest)"
        
        embed = discord.Embed(title=f"{ctx.author.name}'s Balance", color=discord.Color.blue())
        embed.add_field(name="Wallet", value=f"{user[1]} coins")
        embed.add_field(name="Bank", value=f"{user[2]} coins ({user[3]})")
        embed.add_field(name="Loan Debt", value=f"{user[6]} coins (Due: {user[7] or 'None'})")
        embed.add_field(name="Credit Score", value=f"{credit_score} ({credit_status})")
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="daily", description="Claim daily coins")
    async def daily(self, ctx):
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)

        now = datetime.datetime.now().isoformat()
        last_daily = user[5]
        if last_daily:
            last_date = datetime.datetime.fromisoformat(last_daily)
            if (datetime.datetime.now() - last_date).days < 1:
                return await ctx.send("Already claimed daily today!", ephemeral=True)

        bonus = random.randint(100, 500)
        try:
            async with aiosqlite.connect(DB_NAME) as db:
                await db.execute("UPDATE users SET wallet = wallet + ?, last_daily = ? WHERE user_id = ?", 
                               (bonus, now, ctx.author.id))
                await db.commit()
            await ctx.send(f"You claimed {bonus} coins!")
        except aiosqlite.Error as e:
            await ctx.send(f"Database error: {e}", ephemeral=True)

    @commands.hybrid_command(name="work", description="Work a job to earn money (1h cooldown)")
    @commands.cooldown(1, 3600, commands.BucketType.user)
    async def work(self, ctx):
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)
        
        earnings = random.randint(50, 200)
        jobs = [
            f"You worked as a Discord Mod and earned {earnings} coins.",
            f"You flipped burgers and earned {earnings} coins.",
            f"You fixed a bug in production and earned {earnings} coins.",
            f"You walked someone's dog and earned {earnings} coins.",
            f"You streamed on Twitch and earned {earnings} coins."
        ]
        
        try:
            async with aiosqlite.connect(DB_NAME) as db:
                await db.execute("UPDATE users SET wallet = wallet + ? WHERE user_id = ?", (earnings, ctx.author.id))
                await db.commit()
            await ctx.send(random.choice(jobs))
        except aiosqlite.Error as e:
            await ctx.send(f"Database error: {e}", ephemeral=True)

    @commands.hybrid_command(name="beg", description="Beg for spare change (5m cooldown)")
    @commands.cooldown(1, 300, commands.BucketType.user)
    async def beg(self, ctx):
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)
        
        if random.random() < 0.3:
            return await ctx.send("No one gave you anything. Get a job!")
            
        earnings = random.randint(1, 50)
        try:
            async with aiosqlite.connect(DB_NAME) as db:
                await db.execute("UPDATE users SET wallet = wallet + ? WHERE user_id = ?", (earnings, ctx.author.id))
                await db.commit()
            await ctx.send(f"A kind stranger gave you {earnings} coins.")
        except aiosqlite.Error as e:
            await ctx.send(f"Database error: {e}", ephemeral=True)

    @commands.hybrid_command(name="crime", description="Commit a crime (High Risk - 2h cooldown)")
    @commands.cooldown(1, 7200, commands.BucketType.user)
    async def crime(self, ctx):
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)
        
        if random.random() < 0.4: # 40% fail chance
            fine = max(100, int(user[1] * 0.1)) # 10% of wallet or 100 coins
            try:
                async with aiosqlite.connect(DB_NAME) as db:
                    await db.execute("UPDATE users SET wallet = wallet - ? WHERE user_id = ?", (fine, ctx.author.id))
                    await db.commit()
                return await ctx.send(f"🚔 **Busted!** You were caught and fined {fine} coins.")
            except aiosqlite.Error as e:
                return await ctx.send(f"Database error: {e}", ephemeral=True)
            
        earnings = random.randint(300, 1000)
        try:
            async with aiosqlite.connect(DB_NAME) as db:
                await db.execute("UPDATE users SET wallet = wallet + ? WHERE user_id = ?", (earnings, ctx.author.id))
                await db.commit()
            
            crimes = [
                f"You robbed a gas station and got {earnings} coins.",
                f"You hacked a bank ATM and got {earnings} coins.",
                f"You stole a car and sold it for {earnings} coins.",
                f"You engaged in insider trading and made {earnings} coins."
            ]
            await ctx.send(random.choice(crimes))
        except aiosqlite.Error as e:
            await ctx.send(f"Database error: {e}", ephemeral=True)

    @commands.hybrid_command(name="transfer", description="Send coins to another player")
    async def transfer(self, ctx, user: discord.User, amount: str):
        sender = await get_user(ctx.author.id)
        if not sender: return await ctx.send("Register first!", ephemeral=True)
        
        parsed_amount = parse_amount(amount, sender[1])
        if parsed_amount <= 0: return await ctx.send("Positive amount required.", ephemeral=True)
        
        receiver = await get_user(user.id)
        if not receiver: return await ctx.send("User must register.", ephemeral=True)
        
        if sender[1] < parsed_amount: return await ctx.send("Insufficient funds.", ephemeral=True)
            
        if await transfer_funds(ctx.author.id, user.id, parsed_amount):
            await ctx.send(f"Transferred {parsed_amount} coins to {user.name}.")
        else:
            await ctx.send("Transfer failed due to a database error.", ephemeral=True)

    @commands.hybrid_command(name="leaderboard", description="Global rankings")
    @app_commands.choices(category=[
        app_commands.Choice(name="Wealth", value="wealth"),
        app_commands.Choice(name="Stocks", value="stocks")
    ])
    async def leaderboard(self, ctx, category: str = "wealth"):
        if category == "wealth":
            async with aiosqlite.connect(DB_NAME) as db:
                cursor = await db.execute("SELECT user_id, wallet + bank_balance FROM users ORDER BY wallet + bank_balance DESC LIMIT 5")
                top = await cursor.fetchall()
            
            embed = discord.Embed(title="🏆 Wealth Leaderboard", color=discord.Color.gold())
            for i, (uid, bal) in enumerate(top, 1):
                embed.add_field(name=f"#{i}", value=f"<@{uid}>: {bal} coins", inline=False)
            await ctx.send(embed=embed)
        elif category == "stocks":
            async with aiosqlite.connect(DB_NAME) as db:
                # Calculate total stock value for each user
                cursor = await db.execute("""
                    SELECT us.user_id, SUM(us.amount * s.price) as stock_val 
                    FROM user_stocks us 
                    JOIN stocks s ON us.symbol = s.symbol 
                    GROUP BY us.user_id 
                    ORDER BY stock_val DESC 
                    LIMIT 5
                """)
                top = await cursor.fetchall()
                
            embed = discord.Embed(title="📈 Stock Wealth Leaderboard", color=discord.Color.green())
            if not top:
                embed.description = "No stock data yet."
            for i, (uid, val) in enumerate(top, 1):
                embed.add_field(name=f"#{i}", value=f"<@{uid}>: {val} value", inline=False)
            await ctx.send(embed=embed)
        else:
            await ctx.send("Only 'wealth' and 'stocks' categories supported.")

class BankCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_group(name="bank", description="Banking commands")
    async def bank(self, ctx):
        if ctx.invoked_subcommand is None:
            await ctx.send("Use `/bank help` or check available subcommands.", ephemeral=True)

    @bank.command(name="join", description="Join a bank type")
    @app_commands.choices(bank_type=[
        app_commands.Choice(name="Standard", value="Standard"),
        app_commands.Choice(name="Premium", value="Premium"),
        app_commands.Choice(name="Shadow", value="Shadow")
    ])
    async def join(self, ctx, bank_type: str):
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)
        
        if user[8]: # bank_blacklist index
             return await ctx.send("🚫 You are blacklisted from banking services due to poor credit history.", ephemeral=True)

        if bank_type == "Shadow":
            net_worth = await get_net_worth(ctx.author.id)
            if net_worth < 50000:
                return await ctx.send("🕵️ **Shadow Bank Requirement Not Met**\nYou need a Net Worth of 50,000 coins to join.", ephemeral=True)

        cost = 0
        if bank_type == "Premium": cost = 5000
        elif bank_type == "Shadow": cost = 10000
        
        if user[1] < cost:
            # Check if they can take a loan to cover it
            max_loan = 10000
            if user[3] == "Premium": max_loan = 50000
            elif user[3] == "Shadow": max_loan = 100000
            
            available_loan = max_loan - user[6]
            shortfall = cost - user[1]
            
            msg = f"Need {cost} coins for {bank_type} (You have {user[1]})."
            if available_loan >= shortfall:
                msg += f"\n💡 You can take a loan of {shortfall} to afford this! Use `/bank loan {shortfall}`."
            else:
                msg += f"\n❌ Even with a max loan, you can't afford this."
            
            return await ctx.send(msg, ephemeral=True)
            
        async with aiosqlite.connect(DB_NAME) as db:
            if cost > 0:
                await db.execute("UPDATE users SET wallet = wallet - ? WHERE user_id = ?", (cost, ctx.author.id))
            await db.execute("UPDATE users SET bank_type = ? WHERE user_id = ?", (bank_type, ctx.author.id))
            await db.commit()
        await ctx.send(f"Joined {bank_type} bank!")

    @bank.command(name="deposit", description="Deposit coins")
    async def deposit(self, ctx, amount: str):
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)
        
        if user[8]: return await ctx.send("🚫 Account blacklisted.", ephemeral=True)

        parsed_amount = parse_amount(amount, user[1])
        if parsed_amount <= 0: return await ctx.send("Positive amount only.", ephemeral=True)

        if user[1] < parsed_amount: return await ctx.send("Insufficient funds.", ephemeral=True)
            
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute("UPDATE users SET wallet = wallet - ?, bank_balance = bank_balance + ? WHERE user_id = ?", 
                        (parsed_amount, parsed_amount, ctx.author.id))
            await db.commit()
        await ctx.send(f"Deposited {parsed_amount} coins.")

    @bank.command(name="withdraw", description="Withdraw coins")
    async def withdraw(self, ctx, amount: str):
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)
        
        if user[8]: return await ctx.send("🚫 Account blacklisted.", ephemeral=True)

        parsed_amount = parse_amount(amount, user[2])
        if parsed_amount <= 0: return await ctx.send("Positive amount only.", ephemeral=True)

        if user[2] < parsed_amount: return await ctx.send("Insufficient bank funds.", ephemeral=True)
            
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute("UPDATE users SET wallet = wallet + ?, bank_balance = bank_balance - ? WHERE user_id = ?", 
                        (parsed_amount, parsed_amount, ctx.author.id))
            await db.commit()
        await ctx.send(f"Withdrew {parsed_amount} coins.")

    @bank.command(name="loan", description="Take a loan")
    async def loan(self, ctx, amount: int):
        if amount <= 0: return await ctx.send("Positive amount only.", ephemeral=True)
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)
        
        if user[8]: return await ctx.send("🚫 Account blacklisted.", ephemeral=True)
        
        max_loan = 10000
        if user[3] == "Premium": max_loan = 50000
        elif user[3] == "Shadow": max_loan = 100000
        
        if user[6] + amount > max_loan:
            return await ctx.send(f"Loan limit exceeded. Max: {max_loan} (Current Loan: {user[6]})", ephemeral=True)
            
        due_date = (datetime.datetime.now() + datetime.timedelta(hours=3)).isoformat()
        
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute("UPDATE users SET wallet = wallet + ?, loan_balance = loan_balance + ?, loan_due_date = ? WHERE user_id = ?", 
                        (amount, amount, due_date, ctx.author.id))
            await db.commit()
        await ctx.send(f"Loan of {amount} taken. Due in 3 hours.")

    @bank.command(name="payloan", description="Repay loan")
    async def payloan(self, ctx, amount: str):
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)
        
        parsed_amount = parse_amount(amount, user[6]) # user[6] is loan balance
        if parsed_amount <= 0: return await ctx.send("Positive amount only.", ephemeral=True)
        
        pay_amount = min(parsed_amount, user[6])
        if user[1] < pay_amount: return await ctx.send("Insufficient funds.", ephemeral=True)
        
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute("UPDATE users SET wallet = wallet - ?, loan_balance = loan_balance - ? WHERE user_id = ?", 
                        (pay_amount, pay_amount, ctx.author.id))
            
            # Clear due date if fully paid
            if pay_amount == user[6]:
                await db.execute("UPDATE users SET loan_due_date = NULL WHERE user_id = ?", (ctx.author.id,))
                
            await db.commit()
        await ctx.send(f"Repaid {pay_amount} towards loan.")

    @bank.command(name="loans", description="View active loans")
    async def loans(self, ctx):
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)
        
        due_str = "None"
        if user[7]:
            due_dt = datetime.datetime.fromisoformat(user[7])
            due_str = f"<t:{int(due_dt.timestamp())}:R> ({due_dt.strftime('%Y-%m-%d %H:%M')})"
            
        await ctx.send(f"🏦 **Loan Status**\nDebt: {user[6]}\nDue Date: {due_str}")

    @bank.command(name="info", description="Bank Information")
    async def info(self, ctx):
        msg = """
        **🏦 Bank Types & Variable Interest Rates**
        Rates change daily based on market conditions.
        
        **Standard** (Free)
        - Savings APY: 1% - 3%
        - Loan Rate: 5%
        - Max Loan: 10,000
        
        **Premium** (Cost: 5,000)
        - Savings APY: 2% - 4%
        - Loan Rate: 3%
        - Max Loan: 50,000
        
        **Shadow** (Cost: 10,000)
        - Savings APY: 5% - 10%
        - Loan Rate: 10%
        - Max Loan: 100,000
        - **Risk**: 1% chance of losing 20% of balance daily (Heist)
        """
        await ctx.send(msg)

async def stock_symbol_autocomplete(interaction: discord.Interaction, current: str) -> list[app_commands.Choice[str]]:
    async with aiosqlite.connect(DB_NAME) as db:
        # Search for stocks matching the input
        cursor = await db.execute("SELECT symbol FROM stocks WHERE symbol LIKE ? LIMIT 25", (f"{current.upper()}%",))
        stocks = await cursor.fetchall()
    return [app_commands.Choice(name=s[0], value=s[0]) for s in stocks]

class StockCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_group(name="stock", description="Stock market commands")
    async def stock(self, ctx):
        if ctx.invoked_subcommand is None:
            await ctx.send("Use `/stock help` or check available subcommands.", ephemeral=True)

    @stock.command(name="list", description="List available stocks")
    async def list(self, ctx):
        async with aiosqlite.connect(DB_NAME) as db:
            cursor = await db.execute("SELECT symbol, price, volatility FROM stocks")
            stocks = await cursor.fetchall()
            
        embed = discord.Embed(title="Stock Market", color=discord.Color.green())
        for s in stocks:
            embed.add_field(name=s[0], value=f"Price: {s[1]} | Volatility: {s[2]}", inline=False)
        await ctx.send(embed=embed)

    @stock.command(name="inventory", description="View your stock portfolio")
    async def inventory(self, ctx):
        async with aiosqlite.connect(DB_NAME) as db:
            # Join user_stocks with stocks to get current price
            cursor = await db.execute("""
                SELECT us.symbol, us.amount, s.price, s.volatility 
                FROM user_stocks us 
                JOIN stocks s ON us.symbol = s.symbol 
                WHERE us.user_id = ? AND us.amount > 0
            """, (ctx.author.id,))
            portfolio = await cursor.fetchall()

        if not portfolio:
            return await ctx.send("You don't own any stocks.")

        total_value = 0
        embed = discord.Embed(title="📈 Stock Portfolio", color=discord.Color.blue())
        
        for symbol, amount, price, volatility in portfolio:
            value = amount * price
            total_value += value
            embed.add_field(
                name=f"{symbol} ({amount} shares)", 
                value=f"Price: {price} | Value: {value:,}", 
                inline=True
            )
            
        embed.description = f"**Total Portfolio Value:** {total_value:,} coins"
        await ctx.send(embed=embed)

    @stock.command(name="see", description="View stock performance graph")
    @app_commands.autocomplete(symbol=stock_symbol_autocomplete)
    async def see(self, ctx, symbol: str):
        symbol = symbol.upper()
        async with aiosqlite.connect(DB_NAME) as db:
            # Get last 300 points for a clean graph
            cursor = await db.execute("""
                SELECT price FROM stock_history 
                WHERE symbol = ? 
                ORDER BY timestamp DESC 
                LIMIT 100
            """, (symbol,))
            history = await cursor.fetchall()
            
            # Check if stock exists
            cursor = await db.execute("SELECT price FROM stocks WHERE symbol = ?", (symbol,))
            stock = await cursor.fetchone()
            
        if not stock:
            return await ctx.send("Stock not found.", ephemeral=True)
            
        if not history:
            return await ctx.send(f"No history data for {symbol} yet.", ephemeral=True)
            
        # Prepare Data (Reverse because we fetched DESC)
        prices = [h[0] for h in history][::-1]
        
        # Plotting
        plt.style.use('dark_background')
        plt.figure(figsize=(10, 5))
        
        # Color based on trend
        start_price = prices[0]
        end_price = prices[-1]
        color = '#00ff00' if end_price >= start_price else '#ff0000' # Green or Red
        
        plt.plot(prices, linestyle='-', color=color, linewidth=2)
        plt.fill_between(range(len(prices)), prices, min(prices), color=color, alpha=0.1)

        # Fix Y-axis scaling to avoid misleading graphs
        min_p, max_p = min(prices), max(prices)
        range_span = max_p - min_p
        
        # If range is very small (less than 5% of price), force a larger range
        if range_span < (max_p * 0.05):
            center = (min_p + max_p) / 2
            margin = max_p * 0.05  # +/- 5% margin
            plt.ylim(center - margin, center + margin)
        else:
             # Standard padding
            plt.ylim(min_p * 0.98, max_p * 1.02)
        
        # Increase Y-axis tick density
        from matplotlib.ticker import MaxNLocator
        plt.gca().yaxis.set_major_locator(MaxNLocator(nbins=15)) # More ticks

        plt.title(f"{symbol} Live Performance", fontsize=16, color='white')
        plt.xlabel("Time (Recent Ticks)", fontsize=12, color='white')
        plt.ylabel("Price", fontsize=12, color='white')
        plt.grid(True, alpha=0.3)
        
        # Buffer
        buf = io.BytesIO()
        plt.savefig(buf, format='png', bbox_inches='tight', facecolor='#1e1e1e')
        buf.seek(0)
        plt.close()
        
        file = discord.File(buf, filename=f"{symbol}_graph.png")
        embed = discord.Embed(title=f"📈 {symbol} Chart", color=discord.Color.from_str(color))
        embed.set_image(url=f"attachment://{symbol}_graph.png")
        embed.add_field(name="Current Price", value=f"{stock[0]}")
        embed.set_footer(text="Live 10s Updates")
        
        await ctx.send(embed=embed, file=file)

    @stock.command(name="set_channel", description="Set the channel for stock alerts (Admin Only)")
    @commands.has_permissions(manage_channels=True)
    async def set_channel(self, ctx, channel: discord.TextChannel):
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute("""
                INSERT INTO guild_settings (guild_id, stock_channel_id) 
                VALUES (?, ?)
                ON CONFLICT(guild_id) DO UPDATE SET stock_channel_id = ?
            """, (ctx.guild.id, channel.id, channel.id))
            await db.commit()
        await ctx.send(f"✅ Stock alerts will now be sent to {channel.mention}")

    @stock.command(name="buy", description="Buy stocks")
    @app_commands.autocomplete(symbol=stock_symbol_autocomplete)
    async def buy(self, ctx, symbol: str, amount: str):
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)
        
        symbol = symbol.upper()
        try:
            async with aiosqlite.connect(DB_NAME) as db:
                cursor = await db.execute("SELECT price FROM stocks WHERE symbol = ?", (symbol,))
                stock = await cursor.fetchone()
                if not stock: return await ctx.send("Stock not found.", ephemeral=True)
                
                price = stock[0]
                
                if amount.lower() == 'all':
                    parsed_amount = user[1] // price
                elif amount.lower() == 'half':
                    parsed_amount = (user[1] // 2) // price
                else:
                    try:
                        parsed_amount = int(amount)
                    except ValueError:
                         return await ctx.send("Invalid amount.", ephemeral=True)
                
                if parsed_amount <= 0: return await ctx.send("Positive amount only.", ephemeral=True)
                
                cost = price * parsed_amount
                if user[1] < cost: return await ctx.send(f"Need {cost} coins.", ephemeral=True)
                
                await db.execute("UPDATE users SET wallet = wallet - ? WHERE user_id = ?", (cost, ctx.author.id))
                await db.execute("""
                    INSERT INTO user_stocks (user_id, symbol, amount) VALUES (?, ?, ?)
                    ON CONFLICT(user_id, symbol) DO UPDATE SET amount = amount + ?
                """, (ctx.author.id, symbol, parsed_amount, parsed_amount))
                await db.commit()
            await ctx.send(f"Bought {parsed_amount} shares of {symbol} for {cost}.")
        except aiosqlite.Error as e:
            await ctx.send(f"Database error: {e}", ephemeral=True)

    @stock.command(name="sell", description="Sell stocks")
    @app_commands.autocomplete(symbol=stock_symbol_autocomplete)
    async def sell(self, ctx, symbol: str, amount: str):
        symbol = symbol.upper()
        
        try:
            async with aiosqlite.connect(DB_NAME) as db:
                cursor = await db.execute("SELECT amount FROM user_stocks WHERE user_id = ? AND symbol = ?", (ctx.author.id, symbol))
                user_stock = await cursor.fetchone()
                if not user_stock or user_stock[0] <= 0:
                    return await ctx.send("No shares owned.", ephemeral=True)
                
                owned_amount = user_stock[0]
                
                if amount.lower() == 'all':
                    parsed_amount = owned_amount
                elif amount.lower() == 'half':
                    parsed_amount = owned_amount // 2
                else:
                    try:
                         parsed_amount = int(amount)
                    except ValueError:
                         return await ctx.send("Invalid amount.", ephemeral=True)

                if parsed_amount <= 0: return await ctx.send("Positive amount only.", ephemeral=True)
                if owned_amount < parsed_amount: return await ctx.send("Not enough shares.", ephemeral=True)
                    
                cursor = await db.execute("SELECT price FROM stocks WHERE symbol = ?", (symbol,))
                stock = await cursor.fetchone()
                
                revenue = stock[0] * parsed_amount
                await db.execute("UPDATE users SET wallet = wallet + ? WHERE user_id = ?", (revenue, ctx.author.id))
                
                if parsed_amount == owned_amount:
                    await db.execute("DELETE FROM user_stocks WHERE user_id = ? AND symbol = ?", (ctx.author.id, symbol))
                else:
                    await db.execute("UPDATE user_stocks SET amount = amount - ? WHERE user_id = ? AND symbol = ?", 
                            (parsed_amount, ctx.author.id, symbol))
                await db.commit()
            await ctx.send(f"Sold {parsed_amount} shares of {symbol} for {revenue}.")
        except aiosqlite.Error as e:
            await ctx.send(f"Database error: {e}", ephemeral=True)

    @stock.command(name="portfolio", description="View your stocks")
    async def portfolio(self, ctx):
        async with aiosqlite.connect(DB_NAME) as db:
            cursor = await db.execute("""
                SELECT us.symbol, us.amount, s.price 
                FROM user_stocks us 
                JOIN stocks s ON us.symbol = s.symbol 
                WHERE us.user_id = ? AND us.amount > 0
            """, (ctx.author.id,))
            portfolio = await cursor.fetchall()
            
        if not portfolio: return await ctx.send("You have no stocks.")
        
        embed = discord.Embed(title=f"{ctx.author.name}'s Portfolio", color=discord.Color.gold())
        total_val = 0
        for s in portfolio:
            val = s[1] * s[2]
            total_val += val
            embed.add_field(name=s[0], value=f"Shares: {s[1]} | Value: {val}", inline=False)
        embed.set_footer(text=f"Total Value: {total_val}")
        await ctx.send(embed=embed)

    @stock.command(name="market", description="Show market overview")
    async def market(self, ctx):
        async with aiosqlite.connect(DB_NAME) as db:
            cursor = await db.execute("SELECT symbol, price, volatility FROM stocks ORDER BY price DESC LIMIT 5")
            stocks = await cursor.fetchall()
            
        embed = discord.Embed(title="📊 Market Overview", color=discord.Color.blue())
        for s in stocks:
            embed.add_field(name=s[0], value=f"${s[1]} (Vol: {s[2]})", inline=True)
        await ctx.send(embed=embed)

    @stock.command(name="news", description="Latest market news")
    async def news(self, ctx):
        headlines = [
            "Tech sector booming due to new AI chips!",
            "Food shortages cause price hike in agriculture.",
            "Automotive industry slows down supply chain issues.",
            "Gold prices stabilize after recent volatility.",
            "Crypto market sees wild fluctuations as usual."
        ]
        await ctx.send(f"📰 **Market News**: {random.choice(headlines)}")

    @stock.command(name="events", description="List all possible market events")
    async def events(self, ctx):
        msg = """
        **🌍 Global Market Events** (Occur every 1 hour)
        
        **📈 Market Boom** (10% Chance)
        - All stock prices increase by 10%.
        
        **📉 Market Crash** (10% Chance)
        - All stock prices decrease by 10%.
        
        **⛏️ Gold Rush** (15% Chance)
        - 'GOLD' stock price increases by 25%.
        
        **💻 Tech Innovation** (15% Chance)
        - 'TECH' stock price increases by 30%.
        
        **🚀 IPO (Initial Public Offering)** (5% Chance)
        - A new stock is listed or an existing one gets a massive boost.
        
        **💸 Bonus Dividend** (5% Chance)
        - All shareholders receive a 3% cash dividend instantly.
        
        **☁️ Calm Market** (40% Chance)
        - No special event occurs.
        """
        await ctx.send(msg)

    @stock.command(name="short", description="Short sell a stock (High Risk)")
    @app_commands.autocomplete(symbol=stock_symbol_autocomplete)
    async def short(self, ctx, symbol: str, amount: str):
        symbol = symbol.upper()
        
        async with aiosqlite.connect(DB_NAME) as db:
            cursor = await db.execute("SELECT price FROM stocks WHERE symbol = ?", (symbol,))
            stock = await cursor.fetchone()
            if not stock: return await ctx.send("Stock not found.", ephemeral=True)
            current_price = stock[0]
            
            user = await get_user(ctx.author.id)
            if not user: return await ctx.send("Register first!", ephemeral=True)
            
            if amount.lower() == 'all':
                parsed_amount = int(user[1] // (current_price * 1.5))
            elif amount.lower() == 'half':
                parsed_amount = int((user[1] // 2) // (current_price * 1.5))
            else:
                try:
                    parsed_amount = int(amount)
                except ValueError:
                     return await ctx.send("Invalid amount.", ephemeral=True)

            if parsed_amount <= 0: return await ctx.send("Positive amount only.", ephemeral=True)
            
            # Collateral required: 150% of value (standard margin)
            total_value = current_price * parsed_amount
            collateral = int(total_value * 1.5)
            
            if user[1] < collateral: return await ctx.send(f"Need {collateral} coins as collateral.", ephemeral=True)
            
            try:
                await db.execute("UPDATE users SET wallet = wallet - ? WHERE user_id = ?", (collateral, ctx.author.id))
                await db.execute("""
                    INSERT INTO shorts (user_id, symbol, amount, price_at_short) VALUES (?, ?, ?, ?)
                    ON CONFLICT(user_id, symbol) DO UPDATE SET amount = amount + ?, price_at_short = (price_at_short * amount + ? * ?) / (amount + ?)
                """, (ctx.author.id, symbol, parsed_amount, current_price, parsed_amount, current_price, parsed_amount, parsed_amount))
                await db.commit()
                await ctx.send(f"Short sold {parsed_amount} {symbol} at ${current_price}. Collateral: {collateral}.")
            except aiosqlite.Error as e:
                await ctx.send(f"Database error: {e}", ephemeral=True)

    @stock.command(name="cover", description="Cover short position")
    async def cover(self, ctx, symbol: str, amount: str):
        symbol = symbol.upper()
        
        try:
            async with aiosqlite.connect(DB_NAME) as db:
                cursor = await db.execute("SELECT amount, price_at_short FROM shorts WHERE user_id = ? AND symbol = ?", (ctx.author.id, symbol))
                short_pos = await cursor.fetchone()
                if not short_pos or short_pos[0] <= 0: return await ctx.send("No short position.", ephemeral=True)
                
                owned_amount = short_pos[0]
                
                if amount.lower() == 'all':
                    parsed_amount = owned_amount
                elif amount.lower() == 'half':
                    parsed_amount = owned_amount // 2
                else:
                    try:
                         parsed_amount = int(amount)
                    except ValueError:
                         return await ctx.send("Invalid amount.", ephemeral=True)
                
                if parsed_amount <= 0: return await ctx.send("Positive amount only.", ephemeral=True)
                if owned_amount < parsed_amount: return await ctx.send("Not enough shorted shares.", ephemeral=True)
                
                cursor = await db.execute("SELECT price FROM stocks WHERE symbol = ?", (symbol,))
                current_price = (await cursor.fetchone())[0]
                
                entry_price = short_pos[1]
                profit = (entry_price - current_price) * parsed_amount
                collateral_return = int(entry_price * parsed_amount * 1.5)
                payout = collateral_return + profit
                
                await db.execute("UPDATE users SET wallet = wallet + ? WHERE user_id = ?", (payout, ctx.author.id))
                if parsed_amount == owned_amount:
                    await db.execute("DELETE FROM shorts WHERE user_id = ? AND symbol = ?", (ctx.author.id, symbol))
                else:
                    await db.execute("UPDATE shorts SET amount = amount - ? WHERE user_id = ? AND symbol = ?", (parsed_amount, ctx.author.id, symbol))
                await db.commit()
                
            await ctx.send(f"Covered {parsed_amount} {symbol}. Profit/Loss: {profit}. Payout: {payout}")
        except aiosqlite.Error as e:
            await ctx.send(f"Database error: {e}", ephemeral=True)

    @stock.command(name="autotrade", description="Set a limit order")
    @app_commands.choices(order_type=[
        app_commands.Choice(name="Buy Limit", value="buy"),
        app_commands.Choice(name="Sell Limit", value="sell")
    ])
    async def autotrade(self, ctx, symbol: str, price: int, amount: int, order_type: str):
        symbol = symbol.upper()
        try:
            async with aiosqlite.connect(DB_NAME) as db:
                await db.execute("INSERT INTO limit_orders (user_id, symbol, target_price, amount, order_type) VALUES (?, ?, ?, ?, ?)",
                            (ctx.author.id, symbol, price, amount, order_type))
                await db.commit()
            await ctx.send(f"Order placed: {order_type} {amount} {symbol} at ${price}.")
        except aiosqlite.Error as e:
            await ctx.send(f"Database error: {e}", ephemeral=True)

class GuildCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_group(name="guild", description="Guild commands")
    async def guild(self, ctx):
        if ctx.invoked_subcommand is None:
            await ctx.send("Use `/guild help` or check available subcommands.", ephemeral=True)

    @guild.command(name="create", description="Create a guild (Cost: 1000)")
    async def create(self, ctx, name: str):
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)
        if user[1] < 1000: return await ctx.send("Need 1000 coins.", ephemeral=True)
        
        async with aiosqlite.connect(DB_NAME) as db:
            try:
                await db.execute("INSERT INTO guilds (name, owner_id) VALUES (?, ?)", (name, ctx.author.id))
                await db.execute("INSERT INTO guild_members (guild_name, user_id, role) VALUES (?, ?, 'Owner')", 
                            (name, ctx.author.id))
                await db.execute("UPDATE users SET wallet = wallet - 1000 WHERE user_id = ?", (ctx.author.id,))
                await db.commit()
                await ctx.send(f"Guild '{name}' created!")
            except aiosqlite.IntegrityError:
                await ctx.send("Guild name taken or you are already in a guild.", ephemeral=True)

    @guild.command(name="join", description="Join a guild")
    async def join(self, ctx, name: str):
        async with aiosqlite.connect(DB_NAME) as db:
            cursor = await db.execute("SELECT name FROM guilds WHERE name = ?", (name,))
            if not await cursor.fetchone(): return await ctx.send("Guild not found.", ephemeral=True)
            
            try:
                await db.execute("INSERT INTO guild_members (guild_name, user_id) VALUES (?, ?)", (name, ctx.author.id))
                await db.commit()
                await ctx.send(f"Joined {name}!")
            except aiosqlite.IntegrityError:
                await ctx.send("You are already in a guild.", ephemeral=True)

    @guild.command(name="info", description="View guild info")
    async def info(self, ctx, name: str = None):
        async with aiosqlite.connect(DB_NAME) as db:
            if not name:
                cursor = await db.execute("SELECT guild_name FROM guild_members WHERE user_id = ?", (ctx.author.id,))
                res = await cursor.fetchone()
                if not res: return await ctx.send("You are not in a guild.", ephemeral=True)
                name = res[0]
                
            cursor = await db.execute("SELECT * FROM guilds WHERE name = ?", (name,))
            guild = await cursor.fetchone()
            if not guild: return await ctx.send("Guild not found.", ephemeral=True)
            
            cursor = await db.execute("SELECT COUNT(*) FROM guild_members WHERE guild_name = ?", (name,))
            count = (await cursor.fetchone())[0]
            
        embed = discord.Embed(title=f"Guild: {guild[0]}", color=discord.Color.purple())
        embed.add_field(name="Coins", value=guild[2])
        embed.add_field(name="Score", value=guild[3])
        embed.add_field(name="Members", value=count)
        embed.add_field(name="Badges", value=guild[5] or "None")
        await ctx.send(embed=embed)

    @guild.command(name="tradingbattle", description="Guild competition: Compare Portfolio Value")
    async def tradingbattle(self, ctx, target_guild: str):
        try:
            async with aiosqlite.connect(DB_NAME) as db:
                # Get user's guild
                cursor = await db.execute("SELECT guild_name FROM guild_members WHERE user_id = ?", (ctx.author.id,))
                res = await cursor.fetchone()
                if not res: return await ctx.send("You are not in a guild.", ephemeral=True)
                my_guild_name = res[0]
                
                if my_guild_name == target_guild: return await ctx.send("Cannot battle yourself.", ephemeral=True)

                # Calculate My Guild Value
                cursor = await db.execute("SELECT coins FROM guilds WHERE name = ?", (my_guild_name,))
                my_coins = (await cursor.fetchone())[0]
                
                cursor = await db.execute("SELECT gs.amount, s.price FROM guild_stocks gs JOIN stocks s ON gs.symbol = s.symbol WHERE gs.guild_name = ?", (my_guild_name,))
                my_stocks = await cursor.fetchall()
                my_stock_val = sum([s[0] * s[1] for s in my_stocks])
                my_total = my_coins + my_stock_val

                # Calculate Target Guild Value
                cursor = await db.execute("SELECT coins FROM guilds WHERE name = ?", (target_guild,))
                target = await cursor.fetchone()
                if not target: return await ctx.send("Target guild not found.", ephemeral=True)
                target_coins = target[0]
                
                cursor = await db.execute("SELECT gs.amount, s.price FROM guild_stocks gs JOIN stocks s ON gs.symbol = s.symbol WHERE gs.guild_name = ?", (target_guild,))
                target_stocks = await cursor.fetchall()
                target_stock_val = sum([s[0] * s[1] for s in target_stocks])
                target_total = target_coins + target_stock_val
                
                # Battle Result
                embed = discord.Embed(title="⚔️ Guild Trading Battle", color=discord.Color.red())
                embed.add_field(name=my_guild_name, value=f"Value: {my_total}", inline=True)
                embed.add_field(name=target_guild, value=f"Value: {target_total}", inline=True)
                
                if my_total > target_total:
                    win_score = 10
                    msg = f"🏆 **{my_guild_name} Wins!** (+10 Score)"
                    await db.execute("UPDATE guilds SET score = score + 10 WHERE name = ?", (my_guild_name,))
                    await db.commit()
                elif my_total < target_total:
                    msg = f"🏆 **{target_guild} Wins!** (They have higher value)"
                else:
                    msg = "🤝 **It's a Tie!**"

                embed.description = msg
                await ctx.send(embed=embed)
        except aiosqlite.Error as e:
            await ctx.send(f"Database error: {e}", ephemeral=True)

    @guild.command(name="leave", description="Exit guild")
    async def leave(self, ctx):
        try:
            async with aiosqlite.connect(DB_NAME) as db:
                await db.execute("DELETE FROM guild_members WHERE user_id = ?", (ctx.author.id,))
                await db.commit()
            await ctx.send("You left the guild.")
        except aiosqlite.Error as e:
            await ctx.send(f"Database error: {e}", ephemeral=True)

    @guild.command(name="portfolio", description="View guild pooled coins and stocks")
    async def portfolio(self, ctx):
        try:
            async with aiosqlite.connect(DB_NAME) as db:
                # Get user's guild
                cursor = await db.execute("SELECT guild_name FROM guild_members WHERE user_id = ?", (ctx.author.id,))
                res = await cursor.fetchone()
                if not res: return await ctx.send("You are not in a guild.", ephemeral=True)
                guild_name = res[0]
                
                cursor = await db.execute("SELECT coins FROM guilds WHERE name = ?", (guild_name,))
                coins = (await cursor.fetchone())[0]
                
                cursor = await db.execute("SELECT symbol, amount FROM guild_stocks WHERE guild_name = ?", (guild_name,))
                stocks = await cursor.fetchall()
                
            embed = discord.Embed(title=f"🏰 {guild_name} Portfolio", color=discord.Color.purple())
            embed.add_field(name="Pooled Coins", value=f"{coins}", inline=False)
            
            stock_text = ""
            for s, a in stocks:
                stock_text += f"**{s}**: {a} shares\n"
            if not stock_text: stock_text = "No investments yet."
            
            embed.add_field(name="Investments", value=stock_text, inline=False)
            await ctx.send(embed=embed)
        except aiosqlite.Error as e:
            await ctx.send(f"Database error: {e}", ephemeral=True)

    @guild.command(name="invest", description="Buy stocks for guild (Owner Only)")
    async def invest(self, ctx, symbol: str, amount: str):
        symbol = symbol.upper()
        
        try:
            async with aiosqlite.connect(DB_NAME) as db:
                cursor = await db.execute("SELECT guild_name, role FROM guild_members WHERE user_id = ?", (ctx.author.id,))
                res = await cursor.fetchone()
                if not res: return await ctx.send("Not in a guild.", ephemeral=True)
                guild_name, role = res
                
                if role != 'Owner': return await ctx.send("Only the Owner can invest.", ephemeral=True)
                
                cursor = await db.execute("SELECT coins FROM guilds WHERE name = ?", (guild_name,))
                coins = (await cursor.fetchone())[0]
                
                cursor = await db.execute("SELECT price FROM stocks WHERE symbol = ?", (symbol,))
                stock = await cursor.fetchone()
                if not stock: return await ctx.send("Stock not found.", ephemeral=True)
                price = stock[0]
                
                if amount.lower() == 'all':
                    parsed_amount = coins // price
                elif amount.lower() == 'half':
                    parsed_amount = (coins // 2) // price
                else:
                    try:
                        parsed_amount = int(amount)
                    except ValueError:
                         return await ctx.send("Invalid amount.", ephemeral=True)

                if parsed_amount <= 0: return await ctx.send("Positive amount only.", ephemeral=True)
                
                cost = price * parsed_amount
                if coins < cost: return await ctx.send(f"Guild needs {cost} coins.", ephemeral=True)
                
                await db.execute("UPDATE guilds SET coins = coins - ? WHERE name = ?", (cost, guild_name))
                await db.execute("""
                    INSERT INTO guild_stocks (guild_name, symbol, amount) VALUES (?, ?, ?)
                    ON CONFLICT(guild_name, symbol) DO UPDATE SET amount = amount + ?
                """, (guild_name, symbol, parsed_amount, parsed_amount))
                await db.commit()
                
            await ctx.send(f"Guild bought {parsed_amount} {symbol} for {cost} coins.")
        except aiosqlite.Error as e:
            await ctx.send(f"Database error: {e}", ephemeral=True)

    @guild.command(name="divest", description="Sell guild stocks (Owner Only)")
    async def divest(self, ctx, symbol: str, amount: str):
        symbol = symbol.upper()
        
        try:
            async with aiosqlite.connect(DB_NAME) as db:
                cursor = await db.execute("SELECT guild_name, role FROM guild_members WHERE user_id = ?", (ctx.author.id,))
                res = await cursor.fetchone()
                if not res: return await ctx.send("Not in a guild.", ephemeral=True)
                guild_name, role = res
                
                if role != 'Owner': return await ctx.send("Only the Owner can divest.", ephemeral=True)
                
                cursor = await db.execute("SELECT amount FROM guild_stocks WHERE guild_name = ? AND symbol = ?", (guild_name, symbol))
                stock = await cursor.fetchone()
                if not stock or stock[0] <= 0: return await ctx.send("No shares owned.", ephemeral=True)
                
                owned_amount = stock[0]
                
                if amount.lower() == 'all':
                    parsed_amount = owned_amount
                elif amount.lower() == 'half':
                    parsed_amount = owned_amount // 2
                else:
                    try:
                         parsed_amount = int(amount)
                    except ValueError:
                         return await ctx.send("Invalid amount.", ephemeral=True)

                if parsed_amount <= 0: return await ctx.send("Positive amount only.", ephemeral=True)
                if owned_amount < parsed_amount: return await ctx.send("Not enough shares.", ephemeral=True)
                
                cursor = await db.execute("SELECT price FROM stocks WHERE symbol = ?", (symbol,))
                price = (await cursor.fetchone())[0]
                
                revenue = price * parsed_amount
                
                await db.execute("UPDATE guilds SET coins = coins + ? WHERE name = ?", (revenue, guild_name))
                if parsed_amount == owned_amount:
                    await db.execute("DELETE FROM guild_stocks WHERE guild_name = ? AND symbol = ?", (guild_name, symbol))
                else:
                    await db.execute("UPDATE guild_stocks SET amount = amount - ? WHERE guild_name = ? AND symbol = ?", 
                               (parsed_amount, guild_name, symbol))
                await db.commit()
                
            await ctx.send(f"Guild sold {parsed_amount} {symbol} for {revenue} coins.")
        except aiosqlite.Error as e:
            await ctx.send(f"Database error: {e}", ephemeral=True)

    @guild.command(name="donation", description="Gift coins to member")
    async def donation(self, ctx, user: discord.User, amount: str):
        # Just transfer wrapper
        sender = await get_user(ctx.author.id)
        if not sender: return await ctx.send("Register first!", ephemeral=True)

        parsed_amount = parse_amount(amount, sender[1])
        if parsed_amount <= 0: return await ctx.send("Positive amount required.", ephemeral=True)
        
        receiver = await get_user(user.id)
        if not receiver: return await ctx.send("User must register.", ephemeral=True)
        
        if sender[1] < parsed_amount: return await ctx.send("Insufficient funds.", ephemeral=True)
            
        if await transfer_funds(ctx.author.id, user.id, parsed_amount):
            await ctx.send(f"Transferred {parsed_amount} coins to {user.name}.")
        else:
            await ctx.send("Transfer failed due to a database error.", ephemeral=True)

    @guild.command(name="leaderboard", description="Rank guilds")
    async def leaderboard(self, ctx):
        async with aiosqlite.connect(DB_NAME) as db:
            cursor = await db.execute("SELECT name, score FROM guilds ORDER BY score DESC LIMIT 5")
            top = await cursor.fetchall()
            
        embed = discord.Embed(title="🏆 Guild Leaderboard", color=discord.Color.gold())
        for i, (name, score) in enumerate(top, 1):
            embed.add_field(name=f"#{i} {name}", value=f"Score: {score}", inline=False)
        await ctx.send(embed=embed)


class EventCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_group(name="event", description="Event commands")
    async def event(self, ctx):
        if ctx.invoked_subcommand is None:
            await ctx.send("Use `/event help` or check available subcommands.", ephemeral=True)

    @event.command(name="participate", description="Participate in current event")
    async def participate(self, ctx):
        current_event = self.bot.current_event
        
        outcome = "lose"
        amount = 0
        msg = ""
        
        if current_event == "Gold Rush":
            if random.random() < 0.7: # High win chance
                outcome = "win"
                amount = random.randint(200, 1000)
                msg = f"🌟 **Gold Rush!** You found a nugget worth {amount} coins!"
            else:
                msg = "You didn't find any gold."
        elif current_event == "Tech Innovation":
             if random.random() < 0.5:
                 outcome = "win"
                 amount = random.randint(100, 500)
                 msg = f"🚀 **Tech Boom!** Your startup idea earned {amount} coins!"
             else:
                 msg = "Your startup failed."
        elif current_event == "None":
            if random.random() < 0.3:
                outcome = "win"
                amount = random.randint(50, 200)
                msg = f"You found {amount} coins on the street."
            else:
                msg = "Nothing happened."
        else:
            msg = f"Current event ({current_event}) has global effects, but no active participation rewards."

        if outcome == "win":
            try:
                async with aiosqlite.connect(DB_NAME) as db:
                    await db.execute("UPDATE users SET wallet = wallet + ? WHERE user_id = ?", (amount, ctx.author.id))
                    await db.commit()
                await ctx.send(msg)
            except aiosqlite.Error as e:
                await ctx.send(f"Database error: {e}", ephemeral=True)
        else:
            await ctx.send(msg)

    @event.command(name="info", description="Active events")
    async def info(self, ctx):
        event = self.bot.current_event
        desc = {
            "Market Boom": "📈 Stock prices increased by 10%!",
            "Market Crash": "📉 Stock prices dropped by 10%!",
            "Gold Rush": "🌟 Higher chance to find gold with /event participate!",
            "Tech Innovation": "🚀 Tech sector is booming!",
            "None": "No major global events."
        }
        await ctx.send(f"🌍 **Current Event**: {event}\n{desc.get(event, 'Unknown effect.')}")

class BlackjackView(discord.ui.View):
    def __init__(self, ctx, amount, deck, user_hand, dealer_hand):
        super().__init__(timeout=60)
        self.ctx = ctx
        self.deck = deck
        self.dealer_hand = dealer_hand
        self.message = None
        
        # Multi-hand support
        self.hands = [user_hand]
        self.bets = [amount]
        self.current_hand = 0
        
        self.check_split_availability()

    def check_split_availability(self):
        hand = self.hands[self.current_hand]
        if len(self.hands) == 1 and len(hand) == 2 and self.get_rank(hand[0]) == self.get_rank(hand[1]):
            self.split_btn.disabled = False
        else:
            self.split_btn.disabled = True

    def get_rank(self, card):
        return card[:-1]

    def calculate_score(self, hand):
        score = 0
        aces = 0
        for card in hand:
            val = card[:-1]
            if val in ['J', 'Q', 'K']: score += 10
            elif val == 'A': 
                score += 11
                aces += 1
            else: score += int(val)
        
        while score > 21 and aces:
            score -= 10
            aces -= 1
        return score

    def format_hand(self, hand, hide_second=False):
        if hide_second:
            return f"{get_card_display(hand[0])} {CARD_EMOJIS['back']}"
        return " ".join([get_card_display(c) for c in hand])

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.ctx.author.id:
            await interaction.response.send_message("Not your game!", ephemeral=True)
            return False
        return True

    async def next_hand(self, interaction):
        self.current_hand += 1
        if self.current_hand >= len(self.hands):
            await self.dealer_turn(interaction)
        else:
            self.check_split_availability()
            self.double_btn.disabled = False 
            await self.update_view(interaction)

    @discord.ui.button(label="Hit", style=discord.ButtonStyle.green, row=0)
    async def hit(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.double_btn.disabled = True
        self.split_btn.disabled = True
        
        hand = self.hands[self.current_hand]
        hand.append(self.deck.pop())
        score = self.calculate_score(hand)
        
        if score > 21:
            await self.next_hand(interaction)
        else:
            await self.update_view(interaction)

    @discord.ui.button(label="Stand", style=discord.ButtonStyle.red, row=0)
    async def stand(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.next_hand(interaction)

    @discord.ui.button(label="Double Down", style=discord.ButtonStyle.blurple, row=0)
    async def double_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        user = await get_user(self.ctx.author.id)
        current_bet = self.bets[self.current_hand]
        
        if user[1] < sum(self.bets) + current_bet:
             return await interaction.response.send_message("Insufficient funds to double down!", ephemeral=True)
            
        self.bets[self.current_hand] *= 2
        hand = self.hands[self.current_hand]
        hand.append(self.deck.pop())
        
        await self.next_hand(interaction)

    @discord.ui.button(label="Split", style=discord.ButtonStyle.gray, row=1, disabled=True)
    async def split_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        user = await get_user(self.ctx.author.id)
        current_bet = self.bets[self.current_hand]
        
        if user[1] < sum(self.bets) + current_bet:
             return await interaction.response.send_message("Insufficient funds to split!", ephemeral=True)

        hand = self.hands[self.current_hand]
        card1 = hand[0]
        card2 = hand[1]
        
        new_hand1 = [card1, self.deck.pop()]
        new_hand2 = [card2, self.deck.pop()]
        
        self.hands[self.current_hand] = new_hand1
        self.hands.insert(self.current_hand + 1, new_hand2)
        self.bets.insert(self.current_hand + 1, current_bet)
        
        self.split_btn.disabled = True
        await self.update_view(interaction)

    @discord.ui.button(label="Help", style=discord.ButtonStyle.gray, row=1)
    async def help_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(title="Blackjack Rules", color=discord.Color.light_gray())
        embed.add_field(name="Object", value="Beat the dealer's hand without going over 21.", inline=False)
        embed.add_field(name="Card Values", value="• 2-10: Face value\n• J, Q, K: 10\n• A: 1 or 11", inline=False)
        embed.add_field(name="Moves", value="• **Hit**: Take another card.\n• **Stand**: End your turn.\n• **Double Down**: Double bet, take exactly one card.\n• **Split**: Split a pair into two hands (Doubles total bet).", inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def dealer_turn(self, interaction):
        all_busted = True
        for hand in self.hands:
            if self.calculate_score(hand) <= 21:
                all_busted = False
                break
        
        if not all_busted:
            while self.calculate_score(self.dealer_hand) < 17:
                self.dealer_hand.append(self.deck.pop())
        
        await self.end_game(interaction)

    async def end_game(self, interaction, result=None): # result arg kept for compatibility if needed, but unused
        for child in self.children:
            child.disabled = True
            
        dealer_score = self.calculate_score(self.dealer_hand)
        dealer_bust = dealer_score > 21
        
        results_desc = []
        
        try:
            async with aiosqlite.connect(DB_NAME) as db:
                for i, hand in enumerate(self.hands):
                    score = self.calculate_score(hand)
                    bet = self.bets[i]
                    prefix = f"Hand {i+1}: " if len(self.hands) > 1 else ""
                    
                    if score > 21:
                        results_desc.append(f"{prefix}💥 BUST ({score}). Lost {bet}.")
                        await db.execute("UPDATE users SET wallet = wallet - ? WHERE user_id = ?", (bet, self.ctx.author.id))
                    elif dealer_bust:
                        results_desc.append(f"{prefix}🎉 Dealer BUST! Won {bet}.")
                        await db.execute("UPDATE users SET wallet = wallet + ? WHERE user_id = ?", (bet, self.ctx.author.id))
                    elif score > dealer_score:
                        results_desc.append(f"{prefix}🎉 Won! ({score} vs {dealer_score}). Won {bet}.")
                        await db.execute("UPDATE users SET wallet = wallet + ? WHERE user_id = ?", (bet, self.ctx.author.id))
                    elif score < dealer_score:
                        results_desc.append(f"{prefix}💀 Lost. ({dealer_score} vs {score}). Lost {bet}.")
                        await db.execute("UPDATE users SET wallet = wallet - ? WHERE user_id = ?", (bet, self.ctx.author.id))
                    else:
                        results_desc.append(f"{prefix}🤝 Push. ({score}).")
                
                await db.commit()
        except aiosqlite.Error as e:
            results_desc.append(f"⚠️ Database error: {e}")
            
        embed = discord.Embed(title="🃏 Blackjack Final", color=discord.Color.gold())
        hands_str = ""
        for i, hand in enumerate(self.hands):
            s = self.calculate_score(hand)
            hands_str += f"**Hand {i+1}**: {self.format_hand(hand)} ({s})\n"
        
        embed.add_field(name="Your Hands", value=hands_str, inline=False)
        embed.add_field(name="Dealer Hand", value=f"{self.format_hand(self.dealer_hand)} ({dealer_score})", inline=False)
        embed.description = "\n".join(results_desc)
        embed.set_footer(text=f"Cards Remaining: {len(self.deck)}")
        
        await interaction.response.edit_message(embed=embed, view=self)
        self.stop()

    async def update_view(self, interaction):
        embed = discord.Embed(title="🃏 Blackjack", color=discord.Color.blue())
        hands_str = ""
        for i, hand in enumerate(self.hands):
            s = self.calculate_score(hand)
            pointer = "👈 Playing" if i == self.current_hand else ""
            hands_str += f"**Hand {i+1}**: {self.format_hand(hand)} ({s}) {pointer}\n"
            
        embed.add_field(name="Your Hands", value=hands_str, inline=False)
        embed.add_field(name="Dealer Hand", value=f"{self.format_hand(self.dealer_hand, hide_second=True)} (?)", inline=False)
        embed.set_footer(text=f"Cards Remaining: {len(self.deck)}")
        await interaction.response.edit_message(embed=embed, view=self)

class HigherLowerView(discord.ui.View):
    def __init__(self, ctx, amount, deck, current_card):
        super().__init__(timeout=60)
        self.ctx = ctx
        self.amount = amount
        self.deck = deck
        self.current_card = current_card
        self.message = None

    def get_value(self, card):
        val = card[:-1]
        if val == 'J': return 11
        if val == 'Q': return 12
        if val == 'K': return 13
        if val == 'A': return 1 # Ace is lowest
        return int(val)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.ctx.author.id:
            await interaction.response.send_message("Not your game!", ephemeral=True)
            return False
        return True

    async def process_guess(self, interaction, guess):
        next_card = self.deck.pop()
        curr_val = self.get_value(self.current_card)
        next_val = self.get_value(next_card)
        
        won = False
        multiplier = 1
        
        if guess == "higher" and next_val > curr_val: won = True
        elif guess == "lower" and next_val < curr_val: won = True
        elif guess == "same" and next_val == curr_val: 
            won = True
            multiplier = 5 
        
        # Disable game buttons
        for child in self.children:
             if isinstance(child, discord.ui.Button) and child.label and child.label.startswith(("Higher", "Lower", "Same")):
                child.disabled = True
        
        # Enable Play Again
        self.play_again_btn.disabled = False

        embed = discord.Embed(title="📈 Higher or Lower", color=discord.Color.blue())
        embed.add_field(name="Card", value=f"{get_card_display(self.current_card)}", inline=True)
        embed.add_field(name="Next Card", value=f"{get_card_display(next_card)}", inline=True)
        embed.set_footer(text=f"Cards Remaining: {len(self.deck)}")

        try:
            async with aiosqlite.connect(DB_NAME) as db:
                if won:
                    winnings = int(self.amount * multiplier)
                    embed.color = discord.Color.green()
                    if guess == "same":
                        embed.description = f"🎉 **JACKPOT!** {get_card_display(next_card)} is the SAME as {get_card_display(self.current_card)}!\nYou won {winnings} coins (x{multiplier})!"
                    else:
                        embed.description = f"🎉 **Correct!** {get_card_display(next_card)} is {guess} than {get_card_display(self.current_card)}.\nYou won {winnings} coins!"
                    
                    await db.execute("UPDATE users SET wallet = wallet + ? WHERE user_id = ?", (winnings, self.ctx.author.id))
                else:
                    embed.color = discord.Color.red()
                    if next_val == curr_val and guess != "same":
                        embed.description = f"💀 **Tie!** {get_card_display(next_card)} is equal. House wins. Lost {self.amount} coins."
                    else:
                        embed.description = f"💀 **Wrong!** {get_card_display(next_card)} is not {guess} than {get_card_display(self.current_card)}.\nYou lost {self.amount} coins."
                    await db.execute("UPDATE users SET wallet = wallet - ? WHERE user_id = ?", (self.amount, self.ctx.author.id))
                await db.commit()
        except aiosqlite.Error as e:
            embed.description = f"⚠️ Database error: {e}"
            
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Higher (x1)", style=discord.ButtonStyle.green, emoji="⬆️", row=0)
    async def higher(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.process_guess(interaction, "higher")

    @discord.ui.button(label="Lower (x1)", style=discord.ButtonStyle.red, emoji="⬇️", row=0)
    async def lower(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.process_guess(interaction, "lower")

    @discord.ui.button(label="Same (x5)", style=discord.ButtonStyle.gray, emoji="➖", row=0)
    async def same(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.process_guess(interaction, "same")

    @discord.ui.button(label="Play Again", style=discord.ButtonStyle.blurple, row=1, disabled=True)
    async def play_again_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        user = await get_user(self.ctx.author.id)
        if user[1] < self.amount:
            return await interaction.response.send_message("Insufficient funds to play again!", ephemeral=True)
        
        deck = [f"{v}{s}" for v in ['2','3','4','5','6','7','8','9','10','J','Q','K','A'] for s in ['S','H','C','D']]
        random.shuffle(deck)
        current_card = deck.pop()
        
        new_view = HigherLowerView(self.ctx, self.amount, deck, current_card)
        
        embed = discord.Embed(title="📈 Higher or Lower", color=discord.Color.blue())
        embed.description = f"Current Card: **{get_card_display(current_card)}**\nWill the next card be Higher or Lower?"
        embed.set_footer(text=f"Bet: {self.amount} coins | Cards Remaining: {len(deck)}")
        
        await interaction.response.edit_message(embed=embed, view=new_view)
        self.stop()

    @discord.ui.button(label="Help", style=discord.ButtonStyle.gray, row=1)
    async def help_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(title="Higher or Lower Rules", color=discord.Color.light_gray())
        embed.add_field(name="Object", value="Guess whether the next card drawn will be higher, lower, or the same value.", inline=False)
        embed.add_field(name="Options", value="• **Higher**: Wins 1x if next card > current.\n• **Lower**: Wins 1x if next card < current.\n• **Same**: Wins 5x if next card == current.", inline=False)
        embed.add_field(name="Card Values", value="Ace (1) is lowest. King (13) is highest.", inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

class GamesCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(name="coinflip", description="Flip a coin to double your bet")
    async def coinflip(self, ctx, amount: str, choice: str):
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)

        parsed_amount = parse_amount(amount, user[1])
        if parsed_amount <= 0: return await ctx.send("Positive amount only.", ephemeral=True)
        if user[1] < parsed_amount: return await ctx.send("Insufficient funds.", ephemeral=True)
        
        choice = choice.lower()
        if choice not in ["heads", "tails"]:
            return await ctx.send("Choose 'heads' or 'tails'.", ephemeral=True)

        win_choice = random.choice(["heads", "tails"])
        
        async with aiosqlite.connect(DB_NAME) as db:
            if win_choice == choice:
                await db.execute("UPDATE users SET wallet = wallet + ? WHERE user_id = ?", (parsed_amount, ctx.author.id))
                result = f"🎉 **{win_choice.title()}!** You won {parsed_amount} coins!"
            else:
                await db.execute("UPDATE users SET wallet = wallet - ? WHERE user_id = ?", (parsed_amount, ctx.author.id))
                result = f"💀 **{win_choice.title()}!** You lost {parsed_amount} coins."
            await db.commit()
            
        await ctx.send(result)

    @commands.hybrid_command(name="slots", description="Spin the slots for a chance to win big")
    async def slots(self, ctx, amount: str):
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)

        parsed_amount = parse_amount(amount, user[1])
        if parsed_amount <= 0: return await ctx.send("Positive amount only.", ephemeral=True)
        if user[1] < parsed_amount: return await ctx.send("Insufficient funds.", ephemeral=True)

        # Emojis
        items = ["🍒", "🍋", "🍇", "🍉", "🔔", "💎", "7️⃣"]
        # Weighted for fun but house edge
        result = [random.choice(items) for _ in range(3)]
        
        multiplier = 0
        if result[0] == result[1] == result[2]:
            if result[0] == "7️⃣": multiplier = 50
            elif result[0] == "💎": multiplier = 20
            elif result[0] == "🔔": multiplier = 10
            else: multiplier = 5
        elif result[0] == result[1] or result[1] == result[2] or result[0] == result[2]:
            multiplier = 0.5 # Return half bet (loss of half)
        
        winnings = int(parsed_amount * multiplier)
        net_change = winnings - parsed_amount

        try:
            async with aiosqlite.connect(DB_NAME) as db:
                await db.execute("UPDATE users SET wallet = wallet + ? WHERE user_id = ?", (net_change, ctx.author.id))
                await db.commit()
            
            embed = discord.Embed(title="🎰 Slots", color=discord.Color.gold())
            embed.description = f"**| {result[0]} | {result[1]} | {result[2]} |**"
            
            if net_change > 0:
                embed.add_field(name="Result", value=f"JACKPOT! Won {winnings} coins! (x{multiplier})")
            elif net_change == 0:
                 embed.add_field(name="Result", value="Breakeven.")
            else:
                embed.add_field(name="Result", value=f"Lost {abs(net_change)} coins.")
                
            await ctx.send(embed=embed)
        except aiosqlite.Error as e:
            await ctx.send(f"Database error: {e}", ephemeral=True)

    @commands.hybrid_command(name="rps", description="Rock Paper Scissors")
    @app_commands.choices(choice=[
        app_commands.Choice(name="Rock", value="rock"),
        app_commands.Choice(name="Paper", value="paper"),
        app_commands.Choice(name="Scissors", value="scissors")
    ])
    async def rps(self, ctx, amount: str, choice: str):
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)

        parsed_amount = parse_amount(amount, user[1])
        if parsed_amount <= 0: return await ctx.send("Positive amount only.", ephemeral=True)
        if user[1] < parsed_amount: return await ctx.send("Insufficient funds.", ephemeral=True)

        bot_choice = random.choice(["rock", "paper", "scissors"])
        
        # Win logic
        # rock > scissors, scissors > paper, paper > rock
        win = False
        tie = False
        
        if choice == bot_choice:
            tie = True
        elif (choice == "rock" and bot_choice == "scissors") or \
             (choice == "scissors" and bot_choice == "paper") or \
             (choice == "paper" and bot_choice == "rock"):
            win = True
            
        try:
            async with aiosqlite.connect(DB_NAME) as db:
                if tie:
                    msg = f"🤝 Tie! Both chose {bot_choice.title()}. Bet returned."
                elif win:
                    await db.execute("UPDATE users SET wallet = wallet + ? WHERE user_id = ?", (parsed_amount, ctx.author.id))
                    msg = f"🎉 You Won! {choice.title()} beats {bot_choice.title()}. Won {parsed_amount} coins!"
                else:
                    await db.execute("UPDATE users SET wallet = wallet - ? WHERE user_id = ?", (parsed_amount, ctx.author.id))
                    msg = f"💀 You Lost! {bot_choice.title()} beats {choice.title()}. Lost {parsed_amount} coins."
                await db.commit()
            await ctx.send(msg)
        except aiosqlite.Error as e:
            await ctx.send(f"Database error: {e}", ephemeral=True)

    @commands.hybrid_command(name="blackjack", description="Play Blackjack")
    async def blackjack(self, ctx, amount: str):
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)

        parsed_amount = parse_amount(amount, user[1])
        if parsed_amount <= 0: return await ctx.send("Positive amount only.", ephemeral=True)
        if user[1] < parsed_amount: return await ctx.send("Insufficient funds.", ephemeral=True)

        # Use S, H, C, D keys
        deck = [f"{v}{s}" for v in ['2','3','4','5','6','7','8','9','10','J','Q','K','A'] for s in ['S','H','C','D']]
        random.shuffle(deck)
        
        user_hand = [deck.pop(), deck.pop()]
        dealer_hand = [deck.pop(), deck.pop()]
        
        view = BlackjackView(ctx, parsed_amount, deck, user_hand, dealer_hand)
        user_score = view.calculate_score(user_hand)
        
        embed = discord.Embed(title="🃏 Blackjack", color=discord.Color.blue())
        embed.add_field(name="Your Hand", value=f"{view.format_hand(user_hand)} ({user_score})", inline=False)
        embed.add_field(name="Dealer Hand", value=f"{view.format_hand(dealer_hand, hide_second=True)} (?)", inline=False)
        
        msg = await ctx.send(embed=embed, view=view)
        view.message = msg

    @commands.hybrid_command(name="hl", description="Play Higher or Lower")
    async def hl(self, ctx, amount: str):
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)

        parsed_amount = parse_amount(amount, user[1])
        if parsed_amount <= 0: return await ctx.send("Positive amount only.", ephemeral=True)
        if user[1] < parsed_amount: return await ctx.send("Insufficient funds.", ephemeral=True)

        deck = [f"{v}{s}" for v in ['2','3','4','5','6','7','8','9','10','J','Q','K','A'] for s in ['S','H','C','D']]
        random.shuffle(deck)
        
        current_card = deck.pop()
        
        view = HigherLowerView(ctx, parsed_amount, deck, current_card)
        
        embed = discord.Embed(title="📈 Higher or Lower", color=discord.Color.blue())
        embed.description = f"Current Card: **{get_card_display(current_card)}**\nWill the next card be Higher or Lower?"
        embed.set_footer(text="Ace is Low (1), King is High (13)")
        
        msg = await ctx.send(embed=embed, view=view)
        view.message = msg

    @commands.hybrid_command(name="roulette", description="Spin the Roulette")
    @app_commands.choices(bet_type=[
        app_commands.Choice(name="Red (1:1)", value="red"),
        app_commands.Choice(name="Black (1:1)", value="black"),
        app_commands.Choice(name="Odd (1:1)", value="odd"),
        app_commands.Choice(name="Even (1:1)", value="even"),
        app_commands.Choice(name="Green/Zero (35:1)", value="green")
    ])
    async def roulette(self, ctx, amount: str, bet_type: str):
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)

        parsed_amount = parse_amount(amount, user[1])
        if parsed_amount <= 0: return await ctx.send("Positive amount only.", ephemeral=True)
        if user[1] < parsed_amount: return await ctx.send("Insufficient funds.", ephemeral=True)
        
        # 0 is Green. 1-10, 19-28: Odd=Red, Even=Black. 11-18, 29-36: Odd=Black, Even=Red.
        reds = [1,3,5,7,9,12,14,16,18,19,21,23,25,27,30,32,34,36]
        blacks = [2,4,6,8,10,11,13,15,17,20,22,24,26,28,29,31,33,35]
        
        result_num = random.randint(0, 36)
        
        color = "green"
        if result_num in reds: color = "red"
        elif result_num in blacks: color = "black"
        
        is_odd = result_num != 0 and result_num % 2 != 0
        is_even = result_num != 0 and result_num % 2 == 0
        
        won = False
        multiplier = 0
        
        if bet_type == "red" and color == "red":
            won = True; multiplier = 1
        elif bet_type == "black" and color == "black":
            won = True; multiplier = 1
        elif bet_type == "odd" and is_odd:
            won = True; multiplier = 1
        elif bet_type == "even" and is_even:
            won = True; multiplier = 1
        elif bet_type == "green" and result_num == 0:
            won = True; multiplier = 35

        # 1. Initial Embed
        embed_start = discord.Embed(title="🎰 Roulette", color=discord.Color.gold())
        embed_start.description = f"**{ctx.author.name}** placed a bet of **{parsed_amount:,}** coins on **{bet_type.title()}**!"
        embed_start.set_footer(text="Spinning the wheel... (10s)")
        await ctx.send(embed=embed_start)

        # 2. Wait
        await asyncio.sleep(10)
            
        async with aiosqlite.connect(DB_NAME) as db:
            if won:
                winnings = parsed_amount * multiplier
                await db.execute("UPDATE users SET wallet = wallet + ? WHERE user_id = ?", (winnings, ctx.author.id))
                
                embed_win = discord.Embed(title="🎉 You Won!", color=discord.Color.green())
                embed_win.description = f"Result: **{result_num} ({color.title()})**\nYou won **{winnings:,}** coins!"
                await ctx.send(embed=embed_win)
            else:
                await db.execute("UPDATE users SET wallet = wallet - ? WHERE user_id = ?", (parsed_amount, ctx.author.id))
                
                embed_lose = discord.Embed(title="💀 You Lost", color=discord.Color.red())
                embed_lose.description = f"Result: **{result_num} ({color.title()})**\nYou lost **{parsed_amount:,}** coins."
                await ctx.send(embed=embed_lose)
                
            await db.commit()

async def heist_item_autocomplete(interaction: discord.Interaction, current: str) -> list[app_commands.Choice[str]]:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("SELECT name FROM items WHERE name LIKE ? LIMIT 25", (f"%{current}%",))
        items = await cursor.fetchall()
    return [app_commands.Choice(name=item[0], value=item[0]) for item in items]

class ShopSelect(discord.ui.Select):
    def __init__(self, items):
        options = []
        for name, type_, cost, desc in items:
            short_desc = (desc[:95] + '...') if len(desc) > 95 else desc
            options.append(discord.SelectOption(
                label=f"{name} (${cost:,})",
                description=short_desc,
                value=name,
                emoji="🎒" if type_ == "Gear" else "💊"
            ))
        super().__init__(placeholder="Select an item to buy...", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        item_name = self.values[0]
        await interaction.response.defer(ephemeral=True)
        
        async with aiosqlite.connect(DB_NAME) as db:
            cursor = await db.execute("SELECT cost, type FROM items WHERE name = ?", (item_name,))
            res = await cursor.fetchone()
            if not res:
                return await interaction.followup.send("Item not found.", ephemeral=True)
            cost, type_ = res
            
            cursor = await db.execute("SELECT wallet FROM users WHERE user_id = ?", (interaction.user.id,))
            user = await cursor.fetchone()
            
            if not user:
                return await interaction.followup.send("Register first!", ephemeral=True)
            
            if user[0] < cost:
                return await interaction.followup.send(f"You need {cost:,} coins to buy {item_name}.", ephemeral=True)
            
            try:
                await db.execute("UPDATE users SET wallet = wallet - ? WHERE user_id = ?", (cost, interaction.user.id))
                await db.execute("""
                    INSERT INTO user_items (user_id, item_name, amount) VALUES (?, ?, 1)
                    ON CONFLICT(user_id, item_name) DO UPDATE SET amount = amount + 1
                """, (interaction.user.id, item_name))
                await db.commit()
                await interaction.followup.send(f"✅ **Purchased!** You bought {item_name} for {cost:,} coins.", ephemeral=True)
            except Exception as e:
                await interaction.followup.send(f"Error: {e}", ephemeral=True)

class ShopView(discord.ui.View):
    def __init__(self, items):
        super().__init__(timeout=180)
        self.add_item(ShopSelect(items))

class HeistCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.BASE_CHANCE = 20
        self.MIN_CHANCE = 5
        self.MAX_CHANCE = 95
        self.BASE_PAYOUT = 5
        self.MAX_PAYOUT_PCT = 20
        self.MIN_PAYOUT_AMT = 100
        self.MAX_PAYOUT_AMT = 500000
        self.COOLDOWN = 14400 # 4 hours
        self.BOUNTY_COOLDOWN = 7200 # 2 hours
        self.LEADER_FINE = 5000
        self.HUNTER_FINE = 2000
        self.MIN_TARGET_BALANCE = 20000

    async def get_active_modifiers(self, user_id):
        async with aiosqlite.connect(DB_NAME) as db:
            cursor = await db.execute("""
                SELECT i.name, i.value, i.type 
                FROM user_items ui 
                JOIN items i ON ui.item_name = i.name 
                WHERE ui.user_id = ?
            """, (user_id,))
            items = await cursor.fetchall()
        
        success_mod = 0
        payout_mod = 0
        defense_mod = 0
        hunter_mod = 0
        consumables = []
        
        for name, val, type_ in items:
            if type_ == 'Gear':
                if 'Lockpick' in name or 'Drill' in name: success_mod += val
                if 'Van' in name: payout_mod += val
                if 'Tracking' in name: hunter_mod += val
            elif type_ == 'Consumable':
                consumables.append((name, val))
            elif type_ == 'Defense':
                if 'Bodyguard' in name:
                    defense_mod += val # Reduce heist chance
                    hunter_mod += val  # Increase defense roll against hunters
                
        return success_mod, payout_mod, defense_mod, hunter_mod, consumables

    @commands.hybrid_group(name="gear", description="Manage your heist gear")
    async def gear(self, ctx):
        if ctx.invoked_subcommand is None:
            await ctx.send("Use `/gear inventory` or `/gear equip`", ephemeral=True)

    @gear.command(name="inventory", description="View your owned gear")
    async def gear_inventory(self, ctx):
        async with aiosqlite.connect(DB_NAME) as db:
            cursor = await db.execute("""
                SELECT ui.item_name, ui.amount, i.description 
                FROM user_items ui
                JOIN items i ON ui.item_name = i.name
                WHERE ui.user_id = ? AND i.type = 'Gear'
            """, (ctx.author.id,))
            items = await cursor.fetchall()
            
        if not items: return await ctx.send("You have no gear. Visit `/heist shop` to buy some!")
        
        embed = discord.Embed(title="🎒 My Gear", color=discord.Color.orange())
        for name, amt, desc in items:
            embed.add_field(name=f"{name} (x{amt})", value=desc, inline=False)
        await ctx.send(embed=embed)

    @gear.command(name="equip", description="Manage equipped gear")
    async def gear_equip(self, ctx):
         await ctx.send("🔧 **Gear Info:** All owned gear is automatically equipped and active during heists! No manual equipping required.")

    @commands.hybrid_group(name="heist", description="Heist and Bounty System")
    async def heist(self, ctx):
        if ctx.invoked_subcommand is None:
            await ctx.send("Use `/heist help` or check available subcommands.", ephemeral=True)

    @heist.command(name="shop", description="Buy heist gear and consumables")
    async def shop(self, ctx):
        async with aiosqlite.connect(DB_NAME) as db:
            # Order by Type (Gear -> Defense -> Consumable) then Cost
            cursor = await db.execute("""
                SELECT name, type, cost, description 
                FROM items 
                ORDER BY 
                    CASE type 
                        WHEN 'Gear' THEN 1 
                        WHEN 'Defense' THEN 2 
                        WHEN 'Consumable' THEN 3 
                        ELSE 4 
                    END, 
                    cost ASC
            """)
            items = await cursor.fetchall()
        
        embed = discord.Embed(
            title="🕵️ Heist Shop", 
            description="Equip yourself for the next big score!\nUse the **menu below** to purchase items.",
            color=discord.Color.from_rgb(47, 49, 54) # Dark theme
        )
        
        # Group items for display
        grouped = {}
        for name, type_, cost, desc in items:
            if type_ not in grouped: grouped[type_] = []
            grouped[type_].append((name, cost, desc))
            
        type_emojis = {"Gear": "🎒", "Consumable": "💊", "Defense": "🛡️"}
        
        for type_name, item_list in grouped.items():
            emoji = type_emojis.get(type_name, "📦")
            field_value = ""
            for name, cost, desc in item_list:
                field_value += f"> **{name}** — `${cost:,}`\n> *{desc}*\n\n"
            
            embed.add_field(
                name=f"{emoji} {type_name}s", 
                value=field_value, 
                inline=False
            )
        
        view = ShopView(items)
        await ctx.send(embed=embed, view=view)

    @heist.command(name="buy", description="Buy an item")
    @app_commands.autocomplete(item=heist_item_autocomplete)
    async def buy(self, ctx, item: str, amount: str = "1"):
        if amount.lower() == 'all':
            # Need to know cost first to calculate 'all', but 'all' depends on wallet.
            # Complex for buy 'all' without knowing item price first.
            # Let's fetch item price first.
            pass # Handle below
        
        async with aiosqlite.connect(DB_NAME) as db:
            cursor = await db.execute("SELECT cost FROM items WHERE name = ?", (item,))
            res = await cursor.fetchone()
            if not res: return await ctx.send("Item not found.", ephemeral=True)
            unit_cost = res[0]
            
            user = await get_user(ctx.author.id)
            if not user: return await ctx.send("Register first!", ephemeral=True)
            
            if amount.lower() == 'all':
                parsed_amount = user[1] // unit_cost
            elif amount.lower() == 'half':
                parsed_amount = (user[1] // 2) // unit_cost
            else:
                try:
                    parsed_amount = int(amount)
                except ValueError:
                    return await ctx.send("Invalid amount.", ephemeral=True)
            
            if parsed_amount <= 0: return await ctx.send("Positive amount only (or insufficient funds).", ephemeral=True)
            
            cost = unit_cost * parsed_amount
            if user[1] < cost: return await ctx.send(f"Need {cost} coins.", ephemeral=True)
            
            try:
                await db.execute("UPDATE users SET wallet = wallet - ? WHERE user_id = ?", (cost, ctx.author.id))
                await db.execute("""
                    INSERT INTO user_items (user_id, item_name, amount) VALUES (?, ?, ?)
                    ON CONFLICT(user_id, item_name) DO UPDATE SET amount = amount + ?
                """, (ctx.author.id, item, parsed_amount, parsed_amount))
                await db.commit()
                await ctx.send(f"Bought {parsed_amount}x {item} for {cost} coins.")
            except aiosqlite.Error as e:
                await ctx.send(f"Database error: {e}", ephemeral=True)

    @heist.command(name="inventory", description="View your heist items")
    async def inventory(self, ctx):
        async with aiosqlite.connect(DB_NAME) as db:
            cursor = await db.execute("SELECT item_name, amount FROM user_items WHERE user_id = ?", (ctx.author.id,))
            items = await cursor.fetchall()
            
        if not items: return await ctx.send("You have no heist items.")
        
        embed = discord.Embed(title="🎒 Heist Inventory", color=discord.Color.blue())
        for name, amt in items:
            embed.add_field(name=name, value=f"Quantity: {amt}", inline=True)
        await ctx.send(embed=embed)

    @heist.command(name="secure", description="Use a Safe House for 24h immunity")
    async def secure(self, ctx):
        async with aiosqlite.connect(DB_NAME) as db:
            # Check item
            cursor = await db.execute("SELECT amount FROM user_items WHERE user_id = ? AND item_name = 'Safe House'", (ctx.author.id,))
            res = await cursor.fetchone()
            if not res or res[0] < 1: return await ctx.send("You don't have a Safe House.", ephemeral=True)
            
            # Set cooldown
            end_time = datetime.datetime.now() + datetime.timedelta(hours=24)
            await db.execute("INSERT OR REPLACE INTO cooldowns (user_id, command_name, end_time) VALUES (?, 'heist_immunity', ?)", 
                             (ctx.author.id, end_time.isoformat()))
            
            # Consume
            await db.execute("UPDATE user_items SET amount = amount - 1 WHERE user_id = ? AND item_name = 'Safe House'", (ctx.author.id,))
            await db.execute("DELETE FROM user_items WHERE amount <= 0")
            await db.commit()
            
        await ctx.send(f"🏠 **Safe House Active!** You are immune to heists for 24 hours.")

    @heist.command(name="rob", description="Attempt a heist on a user")
    async def rob(self, ctx, target: discord.User, use_consumables: bool = False):
        if target.id == ctx.author.id: return await ctx.send("Cannot rob yourself.", ephemeral=True)
        
        async with aiosqlite.connect(DB_NAME) as db:
            # Check Cooldown
            cursor = await db.execute("SELECT end_time FROM cooldowns WHERE user_id = ? AND command_name = 'heist'", (ctx.author.id,))
            cd = await cursor.fetchone()
            if cd:
                end_time = datetime.datetime.fromisoformat(cd[0])
                if datetime.datetime.now() < end_time:
                    remaining = end_time - datetime.datetime.now()
                    hours, remainder = divmod(int(remaining.total_seconds()), 3600)
                    minutes, seconds = divmod(remainder, 60)
                    return await ctx.send(f"⏳ Heist cooldown! Try again in {hours}h {minutes}m {seconds}s", ephemeral=True)
            
            # Check Target Immunity (Safe House)
            cursor = await db.execute("SELECT end_time FROM cooldowns WHERE user_id = ? AND command_name = 'heist_immunity'", (target.id,))
            cd = await cursor.fetchone()
            if cd:
                end_time = datetime.datetime.fromisoformat(cd[0])
                if datetime.datetime.now() < end_time:
                     return await ctx.send(f"🛡️ Target is in a Safe House! Immune to heists.", ephemeral=True)

            # Check Target Post-Heist Trauma
            cursor = await db.execute("SELECT end_time FROM cooldowns WHERE user_id = ? AND command_name = 'heist_trauma'", (target.id,))
            cd = await cursor.fetchone()
            if cd:
                end_time = datetime.datetime.fromisoformat(cd[0])
                if datetime.datetime.now() < end_time:
                     return await ctx.send(f"🛡️ Target is recovering from a recent heist! Immune.", ephemeral=True)

            # Check Target
            target_user = await get_user(target.id)
            if not target_user: return await ctx.send("Target not registered.", ephemeral=True)
            if target_user[1] < self.MIN_TARGET_BALANCE: return await ctx.send(f"Target must have at least {self.MIN_TARGET_BALANCE} coins.", ephemeral=True)
            
            # Check Attacker
            attacker = await get_user(ctx.author.id)
            if not attacker: return await ctx.send("Register first!", ephemeral=True)
            if attacker[1] < self.LEADER_FINE: return await ctx.send(f"You need at least {self.LEADER_FINE} coins to cover potential fines.", ephemeral=True)

            # Calculate Chance
            s_mod, p_mod, _, _, consumables = await self.get_active_modifiers(ctx.author.id)
            _, _, t_def, _, _ = await self.get_active_modifiers(target.id)
            
            chance = self.BASE_CHANCE + s_mod - t_def
            
            used_consumables_names = []
            if use_consumables:
                for name, val in consumables:
                    if 'Identity' in name: continue
                    
                    if 'Safe Cracker' in name:
                        p_mod += val
                    else:
                        chance += val
                    
                    used_consumables_names.append(name)
            
            chance = max(self.MIN_CHANCE, min(self.MAX_CHANCE, chance))
            
            # Roll
            roll = random.randint(1, 100)
            success = roll <= chance
            
            embed = discord.Embed(title="🕵️ Heist Result", color=discord.Color.red() if not success else discord.Color.green())
            embed.add_field(name="Chance", value=f"{chance}%", inline=True)
            embed.add_field(name="Roll", value=f"{roll}", inline=True)
            
            if success:
                # Payout
                wealth_bonus = 0
                if target_user[1] > 100000:
                    wealth_bonus = min(5.0, (target_user[1] - 100000) // 10000 * 0.01)
                
                payout_pct = self.BASE_PAYOUT + p_mod + wealth_bonus
                payout_pct = min(self.MAX_PAYOUT_PCT, payout_pct)
                
                payout = int(target_user[1] * (payout_pct / 100))
                payout = min(self.MAX_PAYOUT_AMT, max(self.MIN_PAYOUT_AMT, payout))
                
                # Ensure target has enough (should be covered by pct but just in case)
                payout = min(payout, target_user[1])

                await db.execute("UPDATE users SET wallet = wallet + ? WHERE user_id = ?", (payout, ctx.author.id))
                await db.execute("UPDATE users SET wallet = wallet - ? WHERE user_id = ?", (payout, target.id))
                
                # Apply Trauma to Target (6 hours)
                trauma_end = datetime.datetime.now() + datetime.timedelta(hours=6)
                await db.execute("INSERT OR REPLACE INTO cooldowns (user_id, command_name, end_time) VALUES (?, 'heist_trauma', ?)", 
                                 (target.id, trauma_end.isoformat()))
                
                embed.description = f"✅ **Success!** You stole {payout} coins from {target.name}!"
            else:
                # Fail
                fine = self.LEADER_FINE
                await db.execute("UPDATE users SET wallet = wallet - ? WHERE user_id = ?", (fine, ctx.author.id))
                
                msg = f"❌ **Failed!** You were caught and fined {fine} coins."
                
                # Gear Breakage Check (10% chance per gear item)
                cursor = await db.execute("SELECT item_name FROM user_items WHERE user_id = ?", (ctx.author.id,))
                attacker_items = await cursor.fetchall()
                broken_items = []
                for item_name, in attacker_items:
                    # Only check gear
                    cursor2 = await db.execute("SELECT type FROM items WHERE name = ?", (item_name,))
                    itype = await cursor2.fetchone()
                    if itype and itype[0] == 'Gear':
                        if random.randint(1, 100) <= 10: # 10% chance
                             broken_items.append(item_name)
                
                if broken_items:
                     for item in broken_items:
                         await db.execute("UPDATE user_items SET amount = amount - 1 WHERE user_id = ? AND item_name = ?", (ctx.author.id, item))
                         await db.execute("DELETE FROM user_items WHERE amount <= 0")
                     msg += f"\n💥 **Gear Broken:** {', '.join(broken_items)}"

                # Check for False Identity
                has_identity = False
                if use_consumables:
                    # Check if they have False Identity
                    for name, _ in consumables:
                        if 'Identity' in name:
                            has_identity = True
                            used_consumables_names.append(name)
                            msg += "\n🕵️ **False Identity Used:** No bounty placed."
                            break
                
                if not has_identity:
                    bounty_amt = max(10000, int(target_user[1] * 0.02))
                    await db.execute("INSERT INTO bounties (target_id, amount, issuer_id) VALUES (?, ?, ?)", (ctx.author.id, bounty_amt, self.bot.user.id))
                    msg += f"\n🚨 **Bounty Placed:** {bounty_amt} coins on your head!"
                
                embed.description = msg

            # Consume Items
            if used_consumables_names:
                for item in used_consumables_names:
                     await db.execute("UPDATE user_items SET amount = amount - 1 WHERE user_id = ? AND item_name = ?", (ctx.author.id, item))
                     await db.execute("DELETE FROM user_items WHERE amount <= 0")
            
            # Set Cooldown
            next_time = datetime.datetime.now() + datetime.timedelta(seconds=self.COOLDOWN)
            await db.execute("INSERT OR REPLACE INTO cooldowns (user_id, command_name, end_time) VALUES (?, 'heist', ?)", 
                             (ctx.author.id, next_time.isoformat()))
            
            await db.commit()
            await ctx.send(embed=embed)

    @commands.hybrid_group(name="bounty", description="Bounty System")
    async def bounty(self, ctx):
        if ctx.invoked_subcommand is None:
            await ctx.send("Use `/bounty help`.", ephemeral=True)

    @bounty.command(name="place", description="Place a bounty on a user")
    async def place_bounty(self, ctx, target: discord.User, amount: str):
        user = await get_user(ctx.author.id)
        if not user: return await ctx.send("Register first!", ephemeral=True)
        
        parsed_amount = parse_amount(amount, user[1])
        if parsed_amount <= 0: return await ctx.send("Positive amount only.", ephemeral=True)
        
        async with aiosqlite.connect(DB_NAME) as db:
            if user[1] < parsed_amount: return await ctx.send("Insufficient funds.", ephemeral=True)
            
            await db.execute("UPDATE users SET wallet = wallet - ? WHERE user_id = ?", (parsed_amount, ctx.author.id))
            await db.execute("INSERT INTO bounties (target_id, amount, issuer_id) VALUES (?, ?, ?)", (target.id, parsed_amount, ctx.author.id))
            await db.commit()
            
        await ctx.send(f"🚨 Bounty of {parsed_amount} coins placed on {target.name}!")

    @bounty.command(name="list", description="List active bounties")
    async def list_bounties(self, ctx):
        async with aiosqlite.connect(DB_NAME) as db:
            cursor = await db.execute("SELECT target_id, sum(amount) FROM bounties GROUP BY target_id")
            bounties = await cursor.fetchall()
            
        if not bounties: return await ctx.send("No active bounties.")
        
        embed = discord.Embed(title="🚨 Wanted List", color=discord.Color.red())
        for tid, amt in bounties:
            t_user = self.bot.get_user(tid)
            name = t_user.name if t_user else f"ID: {tid}"
            embed.add_field(name=name, value=f"Reward: {amt}", inline=False)
        await ctx.send(embed=embed)

    @bounty.command(name="claim", description="Attempt to claim a bounty")
    async def claim_bounty(self, ctx, target: discord.User):
        async with aiosqlite.connect(DB_NAME) as db:
            # Check Cooldown
            cursor = await db.execute("SELECT end_time FROM cooldowns WHERE user_id = ? AND command_name = 'bounty_claim'", (ctx.author.id,))
            cd = await cursor.fetchone()
            if cd:
                end_time = datetime.datetime.fromisoformat(cd[0])
                if datetime.datetime.now() < end_time:
                    remaining = end_time - datetime.datetime.now()
                    hours, remainder = divmod(int(remaining.total_seconds()), 3600)
                    minutes, seconds = divmod(remainder, 60)
                    return await ctx.send(f"⏳ Bounty cooldown! Try again in {hours}h {minutes}m {seconds}s", ephemeral=True)

            cursor = await db.execute("SELECT sum(amount) FROM bounties WHERE target_id = ?", (target.id,))
            res = await cursor.fetchone()
            if not res or not res[0]: return await ctx.send("No bounty on this user.", ephemeral=True)
            total_bounty = res[0]
            
            # Check Hunter Balance for Fine
            hunter = await get_user(ctx.author.id)
            if not hunter: return await ctx.send("Register first!", ephemeral=True)
            if hunter[1] < self.HUNTER_FINE: return await ctx.send(f"You need at least {self.HUNTER_FINE} coins to cover potential failure fines.", ephemeral=True)

            # Combat Logic
            # Get modifiers
            _, _, _, h_bonus, _ = await self.get_active_modifiers(ctx.author.id)
            _, _, _, t_bonus, _ = await self.get_active_modifiers(target.id)
            
            hunter_roll = random.randint(1, 100)
            target_roll = random.randint(1, 100)
            
            final_hunter = hunter_roll + h_bonus
            final_target = target_roll + t_bonus
            
            embed = discord.Embed(title="🔫 Bounty Hunt", color=discord.Color.orange())
            embed.add_field(name="Your Roll", value=f"{hunter_roll} + {h_bonus} = {final_hunter}", inline=True)
            embed.add_field(name="Target Roll", value=f"{target_roll} + {t_bonus} = {final_target}", inline=True)
            
            if final_hunter > final_target:
                await db.execute("UPDATE users SET wallet = wallet + ? WHERE user_id = ?", (total_bounty, ctx.author.id))
                await db.execute("DELETE FROM bounties WHERE target_id = ?", (target.id,))
                embed.description = f"✅ **Success!** You defeated {target.name} and claimed {total_bounty} coins!"
                embed.color = discord.Color.green()
            else:
                await db.execute("UPDATE users SET wallet = wallet - ? WHERE user_id = ?", (self.HUNTER_FINE, ctx.author.id))
                embed.description = f"❌ **Failed!** {target.name} got away. You paid a fine of {self.HUNTER_FINE} coins."
                embed.color = discord.Color.red()
            
            # Set Cooldown
            next_time = datetime.datetime.now() + datetime.timedelta(seconds=self.BOUNTY_COOLDOWN)
            await db.execute("INSERT OR REPLACE INTO cooldowns (user_id, command_name, end_time) VALUES (?, 'bounty_claim', ?)", 
                             (ctx.author.id, next_time.isoformat()))
                
            await db.commit()
            await ctx.send(embed=embed)

class AdminCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(name="sync", description="Sync application commands (Owner Only)")
    @commands.is_owner()
    async def sync(self, ctx):
        await ctx.send("Syncing commands...")
        try:
            if GUILD_ID:
                guild = discord.Object(id=GUILD_ID)
                self.bot.tree.copy_global_to(guild=guild)
                synced = await self.bot.tree.sync(guild=guild)
                await ctx.send(f"Synced {len(synced)} commands to guild {GUILD_ID}.")
            else:
                synced = await self.bot.tree.sync()
                await ctx.send(f"Synced {len(synced)} commands globally.")
        except Exception as e:
            await ctx.send(f"Sync failed: {e}")

    @commands.hybrid_command(name="addmoney", description="Add money to a user (Restricted)")
    async def addmoney(self, ctx, user: discord.User, amount: int):
        # Restricted to specific user ID
        if ctx.author.id != 1324354578338025533:
            return await ctx.send("🚫 You do not have permission to use this command.", ephemeral=True)
            
        if amount <= 0:
            return await ctx.send("Amount must be positive.", ephemeral=True)
            
        async with aiosqlite.connect(DB_NAME) as db:
            # Check if user exists, if not create them
            cursor = await db.execute("SELECT wallet FROM users WHERE user_id = ?", (user.id,))
            result = await cursor.fetchone()
            
            if not result:
                await db.execute("INSERT INTO users (user_id, wallet, bank_balance) VALUES (?, ?, 0)", (user.id, amount))
            else:
                await db.execute("UPDATE users SET wallet = wallet + ? WHERE user_id = ?", (amount, user.id))
            
            await db.commit()
            
        await ctx.send(f"✅ Added {amount} coins to {user.mention}'s wallet.")

    @commands.hybrid_command(name="removemoney", description="Remove money from a user (Restricted)")
    async def removemoney(self, ctx, user: discord.User, amount: int):
        # Restricted to specific user ID
        if ctx.author.id != 1324354578338025533:
            return await ctx.send("🚫 You do not have permission to use this command.", ephemeral=True)
            
        if amount <= 0:
            return await ctx.send("Amount must be positive.", ephemeral=True)
            
        async with aiosqlite.connect(DB_NAME) as db:
            cursor = await db.execute("SELECT wallet FROM users WHERE user_id = ?", (user.id,))
            result = await cursor.fetchone()
            
            if not result:
                return await ctx.send("User not found in database.", ephemeral=True)
            
            new_balance = result[0] - amount
            # Allow negative balance? Usually yes for admin punishments, but let's stick to 0 floor if preferred. 
            # But "remove money" implies taking it away. Let's allow going into debt or just 0.
            # Usually admins want to just set it to 0 if amount > wallet.
            
            if new_balance < 0:
                new_balance = 0 # Prevent negative wallet for now unless specified
            
            await db.execute("UPDATE users SET wallet = ? WHERE user_id = ?", (new_balance, user.id))
            await db.commit()
            
        await ctx.send(f"✅ Removed {amount} coins from {user.mention}'s wallet. New balance: {new_balance}")

# Bot Setup
class EconomyBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True  # Required for Role Management
        super().__init__(command_prefix='!', intents=intents)
        self.current_event = "None"
        
        # Global Error Handler
        self.tree.on_error = self.on_app_command_error

    async def on_app_command_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        if isinstance(error, app_commands.CommandOnCooldown):
            await interaction.response.send_message(f"⏳ **Cooldown**: Try again in {error.retry_after:.1f}s", ephemeral=True)
        elif isinstance(error, app_commands.MissingPermissions):
            await interaction.response.send_message("🚫 **Permission Denied**: You don't have the required permissions.", ephemeral=True)
        elif isinstance(error, app_commands.BotMissingPermissions):
            await interaction.response.send_message("⚠️ **Bot Error**: I don't have permission to do that!", ephemeral=True)
        else:
            print(f"Command Error: {error}")
            try:
                if interaction.response.is_done():
                    await interaction.followup.send("❌ An unexpected error occurred. Please try again later.", ephemeral=True)
                else:
                    await interaction.response.send_message("❌ An unexpected error occurred. Please try again later.", ephemeral=True)
            except:
                pass

    async def setup_hook(self):
        await init_db()
        await self.add_cog(CoreCog(self))
        await self.add_cog(BankCog(self))
        await self.add_cog(StockCog(self))
        await self.add_cog(GuildCog(self))
        await self.add_cog(EventCog(self))
        await self.add_cog(GamesCog(self))
        await self.add_cog(HeistCog(self))
        await self.add_cog(AdminCog(self))
        
        if not self.market_update.is_running():
            self.market_update.start()
        if not self.interest_update.is_running():
            self.interest_update.start()
        if not self.event_update.is_running():
            self.event_update.start()
        if not self.weekly_update.is_running():
            self.weekly_update.start()
            
    async def on_ready(self):
        print(f'Logged in as {self.user} (ID: {self.user.id})')
        print('------')

    async def on_guild_join(self, guild):
        print(f"Joined new guild: {guild.name} (ID: {guild.id})")



    @tasks.loop(seconds=10)
    async def market_update(self):
        async with aiosqlite.connect(DB_NAME) as db:
            # Fetch stocks with momentum
            cursor = await db.execute("SELECT symbol, price, volatility, momentum FROM stocks")
            stocks = await cursor.fetchall()
            
            # Fetch guild channel settings
            cursor = await db.execute("SELECT guild_id, stock_channel_id FROM guild_settings")
            guild_channels = dict(await cursor.fetchall())
            
            timestamp = datetime.datetime.now().isoformat()

            for symbol, price, volatility, momentum in stocks:
                # 1. Micro-Volatility
                direction = random.choices([-1, 0, 1], weights=[0.45, 0.1, 0.45])[0]
                magnitude = 1
                if volatility > 20 and random.random() < 0.2:
                    magnitude = random.randint(1, 3)
                base_change = direction * magnitude
                
                # 2. Expensive Stock Bias
                if price > 500 and random.random() < 0.05:
                    base_change += 1

                # 3. Random Spike (with Momentum)
                # Base chance 0.05% * momentum (1 or 2)
                spike_chance = 0.0005 * momentum
                
                spiked = False
                new_momentum = momentum
                
                if random.random() < spike_chance:
                    spiked = True
                    # Increase momentum for next time (Max 2x chance logic)
                    new_momentum = 2
                    
                    spike_dir = 1 if random.random() < 0.6 else -1 
                    spike_val = volatility * random.randint(2, 5)
                    base_change += spike_dir * spike_val
                    print(f"🚀 Stock Spike: {symbol} shifted by {base_change} (Momentum: {momentum})")
                    
                    # Announce Positive Spikes
                    if spike_dir == 1:
                        for guild in self.guilds:
                            target_channel = None
                            
                            # Priority 0: Configured Channel
                            conf_channel_id = guild_channels.get(guild.id)
                            if conf_channel_id:
                                target_channel = guild.get_channel(conf_channel_id)
                            
                            # Priority 1: Specific names (Fallback)
                            if not target_channel:
                                for channel in guild.text_channels:
                                    if channel.name in ['stock-market', 'economy', 'stocks', 'general']:
                                        target_channel = channel
                                        break
                            
                            # Priority 2: System Channel
                            if not target_channel:
                                target_channel = guild.system_channel
                                
                            # Priority 3: First text channel
                            if not target_channel and guild.text_channels:
                                target_channel = guild.text_channels[0]
                                
                            if target_channel:
                                try:
                                    await target_channel.send(f"⚠️ ATTENTION EVERYONE!!! ({symbol}) JUST SPIKED BUY IT!!!!!")
                                except Exception as e:
                                    print(f"Failed to send spike alert in {guild.name}: {e}")
                else:
                    # Decay momentum: 10% chance to reset to 1 if it was high
                    if momentum > 1 and random.random() < 0.1:
                        new_momentum = 1

                new_price = max(1, price + base_change)
                
                await db.execute("UPDATE stocks SET price = ?, momentum = ? WHERE symbol = ?", (new_price, new_momentum, symbol))
                
                # Save History
                await db.execute("INSERT INTO stock_history (symbol, price, timestamp) VALUES (?, ?, ?)", 
                               (symbol, new_price, timestamp))
            
            # Prune old history (Keep last 1000)
            if random.random() < 0.01:
                 for symbol, _, _, _ in stocks:
                     await db.execute("""
                         DELETE FROM stock_history 
                         WHERE symbol = ? AND timestamp NOT IN (
                             SELECT timestamp FROM stock_history 
                             WHERE symbol = ? 
                             ORDER BY timestamp DESC 
                             LIMIT 1000
                         )
                     """, (symbol, symbol))
            
            await db.commit()

    @tasks.loop(hours=24)
    async def interest_update(self):
        try:
            async with aiosqlite.connect(DB_NAME) as db:
                # Pre-fetch stock values for Over-leverage check
                cursor = await db.execute("SELECT us.user_id, SUM(us.amount * s.price) FROM user_stocks us JOIN stocks s ON us.symbol = s.symbol GROUP BY us.user_id")
                stock_values = dict(await cursor.fetchall())

                # 1. Interest & Loans
                cursor = await db.execute("SELECT user_id, bank_balance, bank_type, loan_balance, loan_due_date, credit_score, wallet, bank_blacklist FROM users")
                users = await cursor.fetchall()
                
                for user in users:
                    uid, balance, b_type, loan, due_date, credit, wallet, blacklist = user
                    
                    if blacklist: continue # Skip if blacklisted
                    
                    # Variable Interest Rates (Daily)
                    interest_rate = 0.01 # Standard base
                    if b_type == 'Standard': interest_rate = random.uniform(0.01, 0.03)
                    elif b_type == 'Premium': interest_rate = random.uniform(0.02, 0.04)
                    elif b_type == 'Shadow': interest_rate = random.uniform(0.05, 0.10)
                    
                    new_balance = int(balance * (1 + interest_rate))
                    
                    # Loan Growth
                    loan_rate = 0.05
                    if b_type == 'Premium': loan_rate = 0.03
                    elif b_type == 'Shadow': loan_rate = 0.10
                    new_loan = int(loan * (1 + loan_rate))
                    
                    # Over-leverage Risk Check (Margin Call)
                    stock_val = stock_values.get(uid, 0)
                    total_assets = wallet + new_balance + stock_val
                    
                    if new_loan > 0 and total_assets > 0 and (new_loan / total_assets) > 0.8:
                        try:
                            discord_user = await self.fetch_user(uid)
                            await discord_user.send(f"⚠️ **MARGIN CALL**: Your loan ({new_loan}) exceeds 80% of your assets! Penalty applied.")
                        except:
                            pass

                        print(f"User {uid} Over-leveraged! Margin Call Triggered.")
                        margin_penalty = int(new_loan * 0.2) # 20% penalty
                        new_loan += margin_penalty
                        credit = max(0, credit - 50)
                        
                        # Force pay from wallet
                        deduct = min(wallet, margin_penalty)
                        wallet -= deduct
                        new_loan -= deduct
                        
                        await db.execute("UPDATE users SET wallet = ?, credit_score = ? WHERE user_id = ?", (wallet, credit, uid))
                    
                    # Loan Due Date Check & Notifications
                    if loan > 0 and due_date:
                        due_dt = datetime.datetime.fromisoformat(due_date)
                        days_left = (due_dt - datetime.datetime.now()).days
                        
                        # Real DM Notifications
                        msg = None
                        if days_left == 3:
                            msg = f"🏦 **Loan Reminder**: Your loan of {loan} coins is due in 3 days!"
                        elif days_left == 1:
                            msg = f"⚠️ **Urgent**: Loan due tomorrow!"
                        elif days_left == 0:
                            msg = f"⚠️ **Urgent**: Loan due TODAY (within 24h)!"
                        elif days_left < 0:
                            msg = f"🚨 **OVERDUE**: Your loan is overdue! Penalties applied."
                            
                            # Late Penalty
                            penalty = int(loan * 0.15)
                            new_loan += penalty
                            new_credit = max(0, credit - 20)
                            
                            # Wallet Deduction
                            deduct = min(wallet, int(new_loan * 0.1))
                            new_wallet = wallet - deduct
                            new_loan -= deduct
                            
                            # Bank Blacklist Chance (if credit < 300)
                            if new_credit < 300:
                                await db.execute("UPDATE users SET bank_blacklist = 1 WHERE user_id = ?", (uid,))
                            
                            await db.execute("UPDATE users SET credit_score = ?, wallet = ? WHERE user_id = ?", (new_credit, new_wallet, uid))
                        
                        if msg:
                            try:
                                discord_user = await self.fetch_user(uid)
                                await discord_user.send(msg)
                            except:
                                pass

                    # Shadow Bank Heist Risk (1% chance to lose 20% of bank)
                    if b_type == 'Shadow' and random.random() < 0.01:
                        loss = int(new_balance * 0.2)
                        new_balance -= loss
                        try:
                            discord_user = await self.fetch_user(uid)
                            await discord_user.send(f"🕵️ **Shadow Heist**: You lost {loss} coins from your Shadow Bank account!")
                        except:
                            pass

                    await db.execute("UPDATE users SET bank_balance = ?, loan_balance = ? WHERE user_id = ?", 
                                   (new_balance, new_loan, uid))
                
                # 2. Limit Orders (Autotrade)
                orders = await db.execute("SELECT id, user_id, symbol, target_price, amount, order_type FROM limit_orders")
                async for order in orders:
                    oid, uid, sym, target, amt, otype = order
                    cursor = await db.execute("SELECT price FROM stocks WHERE symbol = ?", (sym,))
                    stock = await cursor.fetchone()
                    if not stock: continue
                    current_price = stock[0]
                    
                    executed = False
                    if otype == 'buy' and current_price <= target:
                        # Try buy
                        u_cursor = await db.execute("SELECT wallet FROM users WHERE user_id = ?", (uid,))
                        u_wallet = (await u_cursor.fetchone())[0]
                        cost = current_price * amt
                        if u_wallet >= cost:
                            await db.execute("UPDATE users SET wallet = wallet - ? WHERE user_id = ?", (cost, uid))
                            await db.execute("""
                                INSERT INTO user_stocks (user_id, symbol, amount) VALUES (?, ?, ?)
                                ON CONFLICT(user_id, symbol) DO UPDATE SET amount = amount + ?
                            """, (uid, sym, amt, amt))
                            executed = True
                    
                    elif otype == 'sell' and current_price >= target:
                        # Try sell
                        u_cursor = await db.execute("SELECT amount FROM user_stocks WHERE user_id = ? AND symbol = ?", (uid, sym))
                        u_stock = await u_cursor.fetchone()
                        if u_stock and u_stock[0] >= amt:
                            revenue = current_price * amt
                            await db.execute("UPDATE users SET wallet = wallet + ? WHERE user_id = ?", (revenue, uid))
                            await db.execute("UPDATE user_stocks SET amount = amount - ? WHERE user_id = ? AND symbol = ?", (amt, uid, sym))
                            executed = True
                    
                    if executed:
                        await db.execute("DELETE FROM limit_orders WHERE id = ?", (oid,))
                        print(f"Executed Order {oid} for User {uid}")

                # 3. Inflation Control: Guild Tax (1% Daily)
                cursor = await db.execute("SELECT name, coins FROM guilds")
                guilds = await cursor.fetchall()
                for g_name, g_coins in guilds:
                    if g_coins and g_coins > 0:
                        tax = int(g_coins * 0.01)
                        await db.execute("UPDATE guilds SET coins = coins - ? WHERE name = ?", (tax, g_name))

                await db.commit()
                print("Daily updates applied (Interest, Loans, Guild Tax).")
        except Exception as e:
            print(f"Error in interest_update: {e}")

    @tasks.loop(minutes=30)
    async def event_update(self):
        events = ["Market Boom", "Market Crash", "Gold Rush", "Tech Innovation", "IPO", "Bonus Dividend"]
        weights = [0.15, 0.15, 0.2, 0.2, 0.15, 0.15]
        self.current_event = random.choices(events, weights=weights, k=1)[0]
        print(f"Current Event: {self.current_event}")
        
        # Apply effects
        if self.current_event == "Market Boom":
            async with aiosqlite.connect(DB_NAME) as db:
                await db.execute("UPDATE stocks SET price = price * 1.1")
                await db.commit()
        elif self.current_event == "Market Crash":
            async with aiosqlite.connect(DB_NAME) as db:
                await db.execute("UPDATE stocks SET price = price * 0.9")
                await db.commit()
        elif self.current_event == "Tech Innovation":
             async with aiosqlite.connect(DB_NAME) as db:
                 # Boost TECH stock specifically
                 await db.execute("UPDATE stocks SET price = price * 1.3 WHERE symbol = 'TECH'")
                 await db.commit()
        elif self.current_event == "Gold Rush":
             async with aiosqlite.connect(DB_NAME) as db:
                 # Boost GOLD stock specifically
                 await db.execute("UPDATE stocks SET price = price * 1.25 WHERE symbol = 'GOLD'")
                 await db.commit()
        elif self.current_event == "IPO":
            # List a new stock or boost random one
            new_stocks = [('AI', 200, 20), ('SPACE', 300, 30), ('BIO', 150, 15), ('ROBOT', 250, 25)]
            s = random.choice(new_stocks)
            async with aiosqlite.connect(DB_NAME) as db:
                try:
                    await db.execute("INSERT INTO stocks (symbol, price, volatility) VALUES (?, ?, ?)", s)
                    print(f"IPO Launched: {s[0]}")
                except:
                    # If exists, boost it
                    await db.execute("UPDATE stocks SET price = price * 1.5 WHERE symbol = ?", (s[0],))
                await db.commit()
        elif self.current_event == "Bonus Dividend":
            # Payout 3% to all holders
            async with aiosqlite.connect(DB_NAME) as db:
                cursor = await db.execute("SELECT user_id, symbol, amount FROM user_stocks")
                holdings = await cursor.fetchall()
                for uid, sym, amt in holdings:
                    cursor = await db.execute("SELECT price FROM stocks WHERE symbol = ?", (sym,))
                    price = (await cursor.fetchone())[0]
                    div = int(price * amt * 0.03)
                    if div > 0:
                        await db.execute("UPDATE users SET wallet = wallet + ? WHERE user_id = ?", (div, uid))
                await db.commit()
                print("Bonus Dividends Paid.")

    @tasks.loop(hours=168)
    async def weekly_update(self):
        print("Running Weekly Updates (IPOs & Guild Badges)...")
        async with aiosqlite.connect(DB_NAME) as db:
            # 1. Guild Badges
            # Top Rich Guild
            cursor = await db.execute("SELECT name FROM guilds ORDER BY coins DESC LIMIT 1")
            rich_guild = await cursor.fetchone()
            if rich_guild:
                await db.execute("UPDATE guilds SET badges = '💰 Rich List' WHERE name = ?", (rich_guild[0],))
                print(f"Awarded 'Rich List' badge to {rich_guild[0]}")
            
            # Top Trader Guild (Score)
            cursor = await db.execute("SELECT name FROM guilds ORDER BY score DESC LIMIT 1")
            top_guild = await cursor.fetchone()
            if top_guild:
                 await db.execute("UPDATE guilds SET badges = '📈 Top Traders' WHERE name = ?", (top_guild[0],))
                 print(f"Awarded 'Top Traders' badge to {top_guild[0]}")
            
            # 2. Weekly IPO
            ipo_stock = ('QUANTUM', 500, 50)
            try:
                await db.execute("INSERT INTO stocks (symbol, price, volatility) VALUES (?, ?, ?)", ipo_stock)
                print(f"Weekly IPO: {ipo_stock[0]} launched!")
            except aiosqlite.IntegrityError:
                # If exists, massive boost
                await db.execute("UPDATE stocks SET price = price * 2 WHERE symbol = ?", (ipo_stock[0],))
                print(f"Weekly IPO: {ipo_stock[0]} skyrocketed!")
            
            # 3. Global Inflation Tax (2% on Bank Balances)
            cursor = await db.execute("SELECT user_id, bank_balance FROM users WHERE bank_balance > 0")
            all_users = await cursor.fetchall()
            for uid, bal in all_users:
                tax = int(bal * 0.02)
                if tax > 0:
                    await db.execute("UPDATE users SET bank_balance = bank_balance - ? WHERE user_id = ?", (tax, uid))
                    try:
                        user = await self.fetch_user(uid)
                        await user.send(f"📉 **Inflation Tax**: {tax} coins were deducted from your bank balance (2% weekly tax).")
                    except:
                        pass

            await db.commit()

    @market_update.before_loop
    async def before_market_update(self):
        await self.wait_until_ready()

    @interest_update.before_loop
    async def before_interest_update(self):
        await self.wait_until_ready()

    @event_update.before_loop
    async def before_event_update(self):
        await self.wait_until_ready()

    @weekly_update.before_loop
    async def before_weekly_update(self):
        await self.wait_until_ready()

bot = EconomyBot()

class HelpSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="Account", description="Manage your account", emoji="👤"),
            discord.SelectOption(label="Bank", description="Banking system", emoji="🏦"),
            discord.SelectOption(label="Stock", description="Stock market", emoji="📈"),
            discord.SelectOption(label="Guild", description="Guild system", emoji="🏰"),
            discord.SelectOption(label="Event", description="Global events", emoji="🌍"),
            discord.SelectOption(label="Games", description="Interactive games", emoji="🎲"),
            discord.SelectOption(label="Heist & Bounty", description="Criminal activities", emoji="🕵️"),
            discord.SelectOption(label="Admin", description="Admin commands", emoji="🛡️"),
        ]
        super().__init__(placeholder="Select a category...", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        category = self.values[0]
        embed = discord.Embed(title=f"{category} Commands", color=discord.Color.blue())
        
        if category == "Account":
            embed.add_field(name="/register", value="Create account", inline=False)
            embed.add_field(name="/balance", value="Show balance", inline=False)
            embed.add_field(name="/daily", value="Claim daily coins", inline=False)
            embed.add_field(name="/transfer <user> <amount>", value="Send coins", inline=False)
            embed.add_field(name="/leaderboard", value="View rankings", inline=False)
            embed.add_field(name="/portfolio", value="View your assets", inline=False)
        elif category == "Bank":
            embed.add_field(name="/bank join <type>", value="Join Standard/Premium/Shadow", inline=False)
            embed.add_field(name="/bank deposit <amt>", value="Earn interest", inline=False)
            embed.add_field(name="/bank withdraw <amt>", value="Get cash", inline=False)
            embed.add_field(name="/bank loan <amt>", value="Borrow money", inline=False)
            embed.add_field(name="/bank payloan <amt>", value="Repay loan", inline=False)
            embed.add_field(name="/bank loans", value="Check loan status", inline=False)
        elif category == "Stock":
            embed.add_field(name="/stock list", value="View market", inline=False)
            embed.add_field(name="/stock buy <sym> <amt>", value="Buy shares", inline=False)
            embed.add_field(name="/stock sell <sym> <amt>", value="Sell shares", inline=False)
            embed.add_field(name="/stock short <sym> <amt>", value="Short sell", inline=False)
            embed.add_field(name="/stock cover <sym> <amt>", value="Cover short", inline=False)
            embed.add_field(name="/stock history <sym>", value="View price chart", inline=False)
            embed.add_field(name="/stock autotrade", value="Set limit orders", inline=False)
        elif category == "Guild":
            embed.add_field(name="/guild create <name>", value="Start a guild (1000c)", inline=False)
            embed.add_field(name="/guild join <name>", value="Join a guild", inline=False)
            embed.add_field(name="/guild info [name]", value="View guild stats", inline=False)
            embed.add_field(name="/guild invest/divest", value="Manage guild stocks", inline=False)
            embed.add_field(name="/guild tradingbattle", value="Challenge other guilds", inline=False)
            embed.add_field(name="/guild donation", value="Donate to member", inline=False)
        elif category == "Event":
            embed.add_field(name="/event info", value="Current global event", inline=False)
            embed.add_field(name="/event participate", value="Join event activity", inline=False)
        elif category == "Games":
            embed.add_field(name="/coinflip <amt> <side>", value="Double or nothing", inline=False)
            embed.add_field(name="/slots <amt>", value="Spin the slots", inline=False)
            embed.add_field(name="/rps <amt> <choice>", value="Rock Paper Scissors", inline=False)
            embed.add_field(name="/blackjack <amt>", value="Play Blackjack", inline=False)
            embed.add_field(name="/roulette <amt> <bet>", value="Spin the wheel", inline=False)
            embed.add_field(name="/hl <amt>", value="Higher or Lower", inline=False)
        elif category == "Heist & Bounty":
            embed.add_field(name="/heist shop", value="Buy gear", inline=False)
            embed.add_field(name="/gear inventory", value="View owned gear", inline=False)
            embed.add_field(name="/heist rob <user>", value="Commit a crime", inline=False)
            embed.add_field(name="/heist inventory", value="View contraband", inline=False)
            embed.add_field(name="/heist secure", value="Use Safe House for immunity", inline=False)
            embed.add_field(name="/bounty place <user> <amt>", value="Set a bounty", inline=False)
            embed.add_field(name="/bounty claim <user>", value="Hunt a target", inline=False)
            embed.add_field(name="/bounty list", value="View wanted list", inline=False)
        elif category == "Admin":
            embed.add_field(name="/sync", value="Sync commands", inline=False)
            embed.add_field(name="/addmoney", value="Add coins", inline=False)
            embed.add_field(name="/removemoney", value="Remove coins", inline=False)
            
        await interaction.response.edit_message(embed=embed)

class HelpView(discord.ui.View):
    def __init__(self):
        super().__init__()
        self.add_item(HelpSelect())
        self.add_item(discord.ui.Button(label="Support Server", url="https://discord.gg/ZHZdcQfJ8z"))
        self.add_item(discord.ui.Button(label="Invite Bot", url="https://discord.com/api/oauth2/authorize?client_id=1474382839792402654&permissions=268487680&scope=bot%20applications.commands"))

@bot.tree.command(name="help", description="Show help")
async def help_command(interaction: discord.Interaction):
    embed = discord.Embed(title="Economy Bot Help", description="Select a category below to view commands.", color=discord.Color.blue())
    view = HelpView()
    await interaction.response.send_message(embed=embed, view=view)


if __name__ == "__main__":
    if TOKEN and TOKEN != 'your_token_here':
        bot.run(TOKEN)
    else:
        print("Please set a valid DISCORD_TOKEN in .env file")
