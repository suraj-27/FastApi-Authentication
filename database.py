# Import AsyncSession class for asynchronous database sessions,
# async_sessionmaker to create session objects,
# and create_async_engine to create an asynchronous SQLAlchemy engine.
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Import DeclarativeBase, which is used as the base class
# for all SQLAlchemy ORM models (tables).
from sqlalchemy.orm import DeclarativeBase


# Database connection URL.
# NOTE: This is a synchronous SQLite URL.
# For async SQLAlchemy, it should be:
# "sqlite+aiosqlite:///./blog.db"
SQLALCHEMY_DATABASE_URL = "sqlite+aiosqlite:///./blog.db"


# Create an asynchronous SQLAlchemy engine.
# The engine is responsible for managing the database connection.
engine = create_async_engine(

    # Pass the database URL.
    SQLALCHEMY_DATABASE_URL,

    # SQLite-specific argument.
    # check_same_thread=False allows the database connection
    # to be shared across multiple threads.
    connect_args={"check_same_thread": False},
)


# Create a session factory.
# Every time AsyncSessionLocal() is called,
# it returns a new AsyncSession object.
AsyncSessionLocal = async_sessionmaker(

    # Bind the session to the engine.
    engine,

    # Specify that the session type should be AsyncSession.
    class_=AsyncSession,

    # Prevent SQLAlchemy from expiring ORM objects
    # immediately after commit().
    expire_on_commit=False,
)


# Create a base class for all ORM models.
# Every table class (User, Post, Employee, etc.)
# should inherit from this Base class.
class Base(DeclarativeBase):
    pass


# Dependency function used in FastAPI.
# It provides a database session for each request.
async def get_db():

    # Create a new database session.
    async with AsyncSessionLocal() as session:

        # Yield the session to the API endpoint.
        # After the request finishes, the session is automatically closed.
        yield session