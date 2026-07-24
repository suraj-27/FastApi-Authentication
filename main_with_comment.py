# Import context manager to handle application startup and shutdown events.
from contextlib import asynccontextmanager

# Import Annotated to combine type hints with FastAPI dependencies.
from typing import Annotated

# Import FastAPI core classes and utilities.
from fastapi import FastAPI, HTTPException, Request, status, Depends

# Import exception classes for request validation.
from fastapi.exceptions import RequestValidationError

# Import FastAPI's default exception handlers so they can be reused.
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)

# Import classes for serving static files and rendering HTML templates.
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

# Import Starlette's HTTPException for handling template-based errors.
from starlette.exceptions import HTTPException as StarletteHTTPException

# Import SQLAlchemy query utilities.
from sqlalchemy import select

# Import eager loading utility to load relationships efficiently.
from sqlalchemy.orm import selectinload

# Import asynchronous database session.
from sqlalchemy.ext.asyncio import AsyncSession

# Import application modules. 
import models
from database import engine, Base, get_db
from schemas import (
    PostCreate,
    PostResponse,
    UserCreate,
    UserResponse,
    PostUpdate,
    UserUpdate,
)

# Manage application startup and shutdown events.
# Tables are automatically created when the application starts,
# and the database engine is disposed when the application stops.
@asynccontextmanager
async def lifespan(_app: FastAPI):

    # Startup event
    async with engine.begin() as conn:
        # Create all database tables if they don't already exist.
        await conn.run_sync(Base.metadata.create_all)
    yield
    # Shutdown event
    await engine.dispose()
    
# Create the FastAPI application instance
# and register the lifespan event handler.
app = FastAPI(lifespan=lifespan)

# Serve CSS, JavaScript, images and other static files.
app.mount("/static", StaticFiles(directory="static"), name="static")

# Serve uploaded media files.
app.mount("/media", StaticFiles(directory="media"), name="media")

# Configure Jinja2 template directory.
templates = Jinja2Templates(directory="templates")

# Display all blog posts on the home page.
# The author relationship is eagerly loaded using selectinload
# to avoid lazy loading issues in async SQLAlchemy.
@app.get("/", include_in_schema=False, name="home")
@app.get("/posts", include_in_schema=False, name="posts")
async def home_page(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)]
):

    # Retrieve all posts with their authors.
    result = await db.execute(
        select(models.Post).options(selectinload(models.Post.author))
    )

    posts = result.scalars().all()

    # Render the home template.
    return templates.TemplateResponse(
        request,
        "home.html",
        {
            "posts": posts,
            "title": "Home"
        },
    )
    
# Create a new user.
# Username and email must be unique.
@app.post(
    "/api/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_user(
    user: UserCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
):

    # Check whether the username already exists.
    result = await db.execute(
        select(models.User)
        .where(models.User.username == user.username)
    )

    existing_user = result.scalars().first()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already exists",
        )

    # Check whether the email address already exists.
    result = await db.execute(
        select(models.User)
        .where(models.User.email == user.email)
    )

    existing_user = result.scalars().first()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already exists",
        )

    # Create the new user.
    new_user = models.User(
        username=user.username,
        email=user.email,
    )

    # Add the object to the current session.
    db.add(new_user)

    # Save changes to the database.
    await db.commit()

    # Reload the object to retrieve generated values
    # such as the primary key.
    await db.refresh(new_user)

    return new_user

# Replace all fields of an existing post.
# PUT represents a complete update of the resource.
@app.put("/api/posts/{post_id}", response_model=PostResponse)
async def update_post_full(
    post_id: int,
    post_data: PostCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
):

    # Retrieve the post along with its author relationship.
    result = await db.execute(
        select(models.Post)
        .options(selectinload(models.Post.author))
        .where(models.Post.id == post_id)
    )

    post = result.scalars().first()

    # Return 404 if the post does not exist.
    if not post:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Post not found",
        )

    # Validate the new user when the ownership changes.
    if post_data.user_id != post.user_id:

        result = await db.execute(
            select(models.User)
            .where(models.User.id == post_data.user_id)
        )

        user = result.scalars().first()

        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )

    # Update the post fields.
    post.title = post_data.title
    post.content = post_data.content
    post.user_id = post_data.user_id

    # Persist the changes.
    await db.commit()

    # Refresh the object with the latest database values.
    await db.refresh(post)

    return post

# Handle HTTP exceptions for both API and HTML requests.
# API requests return JSON responses,
# while browser requests render a custom error page.
@app.exception_handler(StarletteHTTPException)
async def general_http_exception_handler(
    request: Request,
    exception: StarletteHTTPException,
):

    # Return JSON for API endpoints.
    if request.url.path.startswith("/api"):
        return await http_exception_handler(request, exception)

    # Render a user-friendly HTML error page.
    return templates.TemplateResponse(
        request,
        "error.html",
        {
            "status_code": exception.status_code,
            "title": exception.status_code,
            "message": exception.detail
            if exception.detail
            else "An error occurred.",
        },
        status_code=exception.status_code,
    )