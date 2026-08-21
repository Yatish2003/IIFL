import json
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

load_dotenv(Path(__file__).resolve().parent / ".env", override=True)

from database import get_db, init_db
from llm import (
    MAX_TEXT_LENGTH,
    LLMConfigError,
    LLMResponseError,
    LLMTimeoutError,
    generate_summary_and_tags,
)
from models import Entry


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="AI Content Assistant", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class EntryCreate(BaseModel):
    text: str


class EntryListItem(BaseModel):
    id: int
    summary: str
    tags: list[str]
    created_at: datetime


class EntryDetail(BaseModel):
    id: int
    text: str
    summary: str
    tags: list[str]
    created_at: datetime


@app.post("/entries", response_model=EntryDetail)
def create_entry(payload: EntryCreate, db: Session = Depends(get_db)):
    text = payload.text if payload.text is not None else ""
    if not text.strip():
        raise HTTPException(status_code=400, detail="Text is required and cannot be empty.")
    if len(text) > MAX_TEXT_LENGTH:
        raise HTTPException(
            status_code=400,
            detail=f"Text exceeds the maximum length of {MAX_TEXT_LENGTH} characters.",
        )

    try:
        result = generate_summary_and_tags(text)
    except LLMTimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except LLMConfigError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except LLMResponseError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    entry = Entry(
        text=text,
        summary=result["summary"],
        tags_json=json.dumps(result["tags"]),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)

    return EntryDetail(
        id=entry.id,
        text=entry.text,
        summary=entry.summary,
        tags=entry.tags,
        created_at=entry.created_at,
    )


@app.get("/entries", response_model=list[EntryListItem])
def list_entries(db: Session = Depends(get_db)):
    rows = db.query(Entry).order_by(Entry.created_at.desc(), Entry.id.desc()).all()
    return [
        EntryListItem(
            id=row.id,
            summary=row.summary,
            tags=row.tags,
            created_at=row.created_at,
        )
        for row in rows
    ]


@app.get("/entries/{entry_id}", response_model=EntryDetail)
def get_entry(entry_id: int, db: Session = Depends(get_db)):
    entry = db.get(Entry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Entry not found.")
    return EntryDetail(
        id=entry.id,
        text=entry.text,
        summary=entry.summary,
        tags=entry.tags,
        created_at=entry.created_at,
    )
