# Scalability & Production Roadmap

This document outlines the steps to take this bot from a single-server instance to a sharded, multi-server production application handling thousands of users.

## 1. Database Migration: SQLite to PostgreSQL
The current `aiosqlite` implementation is perfect for development and small-to-medium servers (up to ~50k users). However, for high-concurrency environments, **PostgreSQL** is required.

### Why Switch?
- **Concurrency**: SQLite locks the entire database for writes. PostgreSQL supports row-level locking, allowing thousands of simultaneous transactions.
- **Data Integrity**: strict typing and advanced constraints.
- **Backup/Replication**: Point-in-time recovery and read replicas.

### Implementation Plan
1.  **Install AsyncPG**:
    ```bash
    pip install asyncpg
    ```
2.  **Refactor Database Connection**:
    Replace `aiosqlite.connect` context managers with a global connection pool.
    ```python
    # database.py
    import asyncpg

    pool = None

    async def init_pool():
        global pool
        pool = await asyncpg.create_pool(dsn="postgresql://user:pass@localhost/economy_db")

    async def get_db():
        async with pool.acquire() as conn:
            yield conn
    ```
3.  **Update SQL Syntax**:
    - Replace `?` placeholders with `$1`, `$2`, etc.
    - Adjust `INSERT OR IGNORE` to `INSERT ... ON CONFLICT DO NOTHING`.

## 2. Schema Management: Alembic
Hardcoded `CREATE TABLE` strings are error-prone. Use **Alembic** for version control of your database schema.

1.  **Initialize Alembic**:
    ```bash
    alembic init alembic
    ```
2.  **Define Models**: Use `SQLAlchemy` to define table structures in Python.
3.  **Generate Migrations**:
    ```bash
    alembic revision --autogenerate -m "add_bank_blacklist"
    ```
4.  **Apply Migrations**:
    ```bash
    alembic upgrade head
    ```

## 3. Bot Sharding
When the bot reaches ~2,500 servers, Discord requires sharding.
- **Discord.py** handles sharding automatically if you use `AutoShardedBot`.
- **Process**:
    ```python
    bot = commands.AutoShardedBot(...)
    ```

## 4. Redis for Caching
To reduce database load, implement **Redis** for frequently accessed data:
- **Leaderboards**: Calculate once every 10 minutes and cache in Redis.
- **User Profiles**: Cache user balance/inventory for fast `/balance` checks.
- **Cooldowns**: Move command cooldown tracking to Redis for persistence across restarts.

## 5. Containerization (Docker)
Wrap the application in Docker for consistent deployment.
```dockerfile
FROM python:3.9-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["python", "bot.py"]
```
