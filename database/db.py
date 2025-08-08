import logging
from typing import Optional

import asyncpg

from config import DATABASE_URL

logger = logging.getLogger(__name__)


class Database:
    """Minimal async PostgreSQL wrapper for user stats and activity logging."""

    def __init__(self) -> None:
        self.pool: Optional[asyncpg.Pool] = None

    async def connect(self) -> None:
        if not DATABASE_URL:
            logger.warning("DATABASE_URL is not set. Database features are disabled.")
            return
        try:
            self.pool = await asyncpg.create_pool(DATABASE_URL, min_size=1, max_size=5)
            await self._create_tables()
            logger.info("Connected to PostgreSQL and ensured tables exist")
        except Exception as exc:
            logger.error(f"Failed to connect to PostgreSQL: {exc}")
            self.pool = None

    async def _create_tables(self) -> None:
        if not self.pool:
            return
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id BIGINT PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    last_name TEXT,
                    first_seen TIMESTAMP DEFAULT NOW(),
                    last_seen TIMESTAMP DEFAULT NOW(),
                    total_actions INTEGER DEFAULT 0
                );
                """
            )
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS user_activity (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT REFERENCES users(user_id),
                    action TEXT NOT NULL,
                    city TEXT,
                    created_at TIMESTAMP DEFAULT NOW()
                );
                """
            )
            await conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_user_activity_user_id ON user_activity(user_id);
                """
            )
            await conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_user_activity_created_at ON user_activity(created_at);
                """
            )

    async def log_user_activity(
        self,
        user_id: int,
        action: str,
        city: Optional[str] = None,
        username: Optional[str] = None,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
    ) -> None:
        if not self.pool:
            return
        try:
            async with self.pool.acquire() as conn:
                await conn.execute(
                    """
                    INSERT INTO users (user_id, username, first_name, last_name)
                    VALUES ($1, $2, $3, $4)
                    ON CONFLICT (user_id) DO UPDATE SET
                        username = EXCLUDED.username,
                        first_name = EXCLUDED.first_name,
                        last_name = EXCLUDED.last_name,
                        last_seen = NOW(),
                        total_actions = users.total_actions + 1;
                    """,
                    user_id,
                    username,
                    first_name,
                    last_name,
                )
                await conn.execute(
                    """
                    INSERT INTO user_activity (user_id, action, city)
                    VALUES ($1, $2, $3);
                    """,
                    user_id,
                    action,
                    city,
                )
        except Exception as exc:
            logger.error(f"Failed to log user activity: {exc}")

    async def get_basic_stats(self) -> dict:
        if not self.pool:
            return {}
        async with self.pool.acquire() as conn:
            total_users = await conn.fetchval("SELECT COUNT(*) FROM users")
            active_7d = await conn.fetchval(
                """
                SELECT COUNT(DISTINCT user_id) FROM user_activity
                WHERE created_at >= NOW() - INTERVAL '7 days'
                """
            )
            active_24h = await conn.fetchval(
                """
                SELECT COUNT(DISTINCT user_id) FROM user_activity
                WHERE created_at >= NOW() - INTERVAL '24 hours'
                """
            )
            top_commands = await conn.fetch(
                """
                SELECT action, COUNT(*) AS cnt
                FROM user_activity
                WHERE created_at >= NOW() - INTERVAL '7 days'
                GROUP BY action
                ORDER BY cnt DESC
                LIMIT 5
                """
            )
            top_cities = await conn.fetch(
                """
                SELECT city, COUNT(*) AS cnt
                FROM user_activity
                WHERE city IS NOT NULL
                  AND created_at >= NOW() - INTERVAL '7 days'
                GROUP BY city
                ORDER BY cnt DESC
                LIMIT 5
                """
            )
        return {
            "total_users": total_users or 0,
            "active_users_7d": active_7d or 0,
            "active_users_24h": active_24h or 0,
            "top_commands": [{"action": r["action"], "count": r["cnt"]} for r in top_commands],
            "top_cities": [{"city": r["city"], "count": r["cnt"]} for r in top_cities],
        }


