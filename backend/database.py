"""
Database connection and session management
"""

import os
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool
from models import Base
import asyncpg
from typing import AsyncGenerator

# Database configuration
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/orders")
ASYNC_DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://")

# Create async engine
engine = create_async_engine(
    ASYNC_DATABASE_URL,
    poolclass=NullPool,
    echo=os.getenv("DEBUG", "false").lower() == "true"
)

# Create async session factory
AsyncSessionLocal = sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency to get database session
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

async def init_db():
    """
    Create all tables
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

class DatabaseService:
    """
    Database service for common operations
    """
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def fetch_one(self, query: str, *args):
        """Execute query and fetch one result"""
        result = await self.session.execute(query, args)
        return result.fetchone()
    
    async def fetch_all(self, query: str, *args):
        """Execute query and fetch all results"""
        result = await self.session.execute(query, args)
        return result.fetchall()
    
    async def fetch_val(self, query: str, *args):
        """Execute query and fetch single value"""
        result = await self.session.execute(query, args)
        row = result.fetchone()
        return row[0] if row else None
    
    async def execute(self, query: str, *args):
        """Execute query and return affected rows count"""
        result = await self.session.execute(query, args)
        await self.session.commit()
        return result.rowcount

# Raw connection for direct SQL operations (used in MCP tools)
async def get_raw_connection():
    """
    Get raw asyncpg connection for direct SQL operations
    """
    db_url = os.getenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/orders")
    return await asyncpg.connect(db_url)