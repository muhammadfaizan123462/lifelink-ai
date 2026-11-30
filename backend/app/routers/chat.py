"""Chat module (Module 4): 1:1 conversations and messages.

Attachments are images/PDF only (validated by extension; the 10 MB limit
is enforced on the upload endpoint in utils). New messages are broadcast
over WS via app.main.broadcast (async, so send is async def). Blocking sets
Conversation.is_blocked, which stops further messages in that conversation.
"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.main import broadcast
from app.models import (
    CommunityReport,
    Conversation,
    ConversationParticipant,
    Message,
    User,
)
from app.schemas import (
    ConversationCreate,
    ConversationOut,
    MessageCreate,
    MessageOut,
    PublicUserOut,
    ReportCreate,
)

router = APIRouter(prefix="/chat", tags=["chat"])

ALLOWED_ATTACHMENT_EXTS = {
    ".jpg": "image",
    ".jpeg": "image",
    ".png": "image",
    ".gif": "image",
    ".webp": "image",
    ".pdf": "pdf",
}


def _participant_ids(db: Session, conversation_id: int) -> list[int]:
    rows = (
        db.query(ConversationParticipant)
        .filter(ConversationParticipant.conversation_id == conversation_id)
        .all()
    )
    return [r.user_id for r in rows]


def _is_participant(db: Session, conversation_id: int, user_id: int) -> bool:
    return (
        db.query(ConversationParticipant)
        .filter(
            ConversationParticipant.conversation_id == conversation_id,
            ConversationParticipant.user_id == user_id,
        )
        .first()
        is not None
    )


def _conversation_or_404(db: Session, conversation_id: int) -> Conversation:
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


def _public_user(db: Session, user_id: int) -> PublicUserOut:
    user = db.query(User).filter(User.id == user_id).first()
    return PublicUserOut(
        id=user_id,
        name=user.name if user else "Unknown",
        role=user.role if user else "donor",
        city=user.city if user else None,
        verified=bool(user and user.is_verified),
    )


def _conversation_out(db: Session, conv: Conversation, viewer_id: int) -> ConversationOut:
    participant_ids = _participant_ids(db, conv.id)
    last = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id)
        .order_by(Message.created_at.desc())
        .first()
    )
    unread = (
        db.query(Message)
        .filter(
            Message.conversation_id == conv.id,
            Message.sender_id != viewer_id,
            Message.is_read.is_(False),
        )
        .count()
    )
    return ConversationOut(
        id=conv.id,
        participants=[_public_user(db, uid) for uid in participant_ids],
        context_type=conv.context_type,
        context_id=conv.context_id,
        last_message=last.body if last else None,
        unread_count=unread,
        created_at=conv.created_at,
    )


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ConversationParticipant)
        .filter(ConversationParticipant.user_id == current_user.id)
        .all()
    )
    out = []
    for row in rows:
        conv = db.query(Conversation).filter(Conversation.id == row.conversation_id).first()
        if conv is not None:
            out.append(_conversation_out(db, conv, current_user.id))
    out.sort(key=lambda c: c.created_at or datetime.min, reverse=True)
    return out


@router.post("/conversations", response_model=ConversationOut, status_code=201)
def create_conversation(
    payload: ConversationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.participant_id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot start a conversation with yourself")
    other = db.query(User).filter(User.id == payload.participant_id).first()
    if other is None:
        raise HTTPException(status_code=404, detail="Participant not found")
    # Reuse an existing 1:1 conversation between the two users.
    mine = (
        db.query(ConversationParticipant)
        .filter(ConversationParticipant.user_id == current_user.id)
        .all()
    )
    for row in mine:
        others = _participant_ids(db, row.conversation_id)
        if set(others) == {current_user.id, payload.participant_id}:
            conv = _conversation_or_404(db, row.conversation_id)
            return _conversation_out(db, conv, current_user.id)
    conv = Conversation(context_type=payload.context_type, context_id=payload.context_id)
    db.add(conv)
    db.flush()
    db.add(ConversationParticipant(conversation_id=conv.id, user_id=current_user.id))
    db.add(ConversationParticipant(conversation_id=conv.id, user_id=payload.participant_id))
    db.commit()
    db.refresh(conv)
    return _conversation_out(db, conv, current_user.id)


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageOut])
def list_messages(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _conversation_or_404(db, conversation_id)
    if not _is_participant(db, conversation_id, current_user.id):
        raise HTTPException(status_code=403, detail="You are not a participant in this conversation")
    rows = (
        db.query(Message)
        .filter(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc())
        .all()
    )
    out = []
    for m in rows:
        sender = db.query(User).filter(User.id == m.sender_id).first()
        out.append(
            MessageOut(
                id=m.id,
                conversation_id=m.conversation_id,
                sender_id=m.sender_id,
                sender_name=sender.name if sender else None,
                body=m.body,
                attachment_url=m.attachment_url,
                attachment_type=m.attachment_type,
                is_read=bool(m.is_read),
                created_at=m.created_at,
            )
        )
    return out


@router.post("/conversations/{conversation_id}/messages", response_model=MessageOut, status_code=201)
async def send_message(
    conversation_id: int,
    payload: MessageCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = _conversation_or_404(db, conversation_id)
    if not _is_participant(db, conversation_id, current_user.id):
        raise HTTPException(status_code=403, detail="You are not a participant in this conversation")
    if conv.is_blocked:
        raise HTTPException(
            status_code=403, detail="This conversation has been blocked; no further messages can be sent"
        )
    attachment_type = payload.attachment_type
    if payload.attachment_url:
        url = payload.attachment_url.lower().split("?")[0]
        ext = "." + url.rsplit(".", 1)[-1] if "." in url else ""
        inferred = ALLOWED_ATTACHMENT_EXTS.get(ext)
        if inferred is None:
            raise HTTPException(
                status_code=422, detail="Attachments must be images (jpg, png, gif, webp) or PDF"
            )
        attachment_type = attachment_type or inferred
        if attachment_type != inferred:
            raise HTTPException(status_code=422, detail="Attachment type does not match the file")
    message = Message(
        conversation_id=conversation_id,
        sender_id=current_user.id,
        body=payload.body,
        attachment_url=payload.attachment_url,
        attachment_type=attachment_type,
        is_read=False,
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    for uid in _participant_ids(db, conversation_id):
        if uid != current_user.id:
            try:
                await broadcast(
                    uid,
                    {
                        "type": "chat_message",
                        "title": f"New message from {current_user.name}",
                        "body": payload.body[:200],
                        "link": f"/chat/{conversation_id}",
                    },
                )
            except Exception:
                pass
    return MessageOut(
        id=message.id,
        conversation_id=message.conversation_id,
        sender_id=message.sender_id,
        sender_name=current_user.name,
        body=message.body,
        attachment_url=message.attachment_url,
        attachment_type=message.attachment_type,
        is_read=False,
        created_at=message.created_at,
    )


@router.post("/conversations/{conversation_id}/read", response_model=dict)
def mark_read(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _conversation_or_404(db, conversation_id)
    if not _is_participant(db, conversation_id, current_user.id):
        raise HTTPException(status_code=403, detail="You are not a participant in this conversation")
    updated = (
        db.query(Message)
        .filter(
            Message.conversation_id == conversation_id,
            Message.sender_id != current_user.id,
            Message.is_read.is_(False),
        )
        .update({"is_read": True})
    )
    db.commit()
    return {"read": True, "messages_marked": updated}


@router.post("/conversations/{conversation_id}/report", response_model=dict, status_code=201)
def report_conversation(
    conversation_id: int,
    payload: ReportCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _conversation_or_404(db, conversation_id)
    if not _is_participant(db, conversation_id, current_user.id):
        raise HTTPException(status_code=403, detail="You are not a participant in this conversation")
    db.add(
        CommunityReport(
            post_id=None,
            comment_id=None,
            reporter_id=current_user.id,
            reason=payload.reason,
            details=f"Chat conversation {conversation_id}. {payload.details or ''}".strip(),
            status="open",
        )
    )
    db.commit()
    return {"reported": True, "conversation_id": conversation_id}


@router.post("/conversations/{conversation_id}/block", response_model=dict)
def block_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = _conversation_or_404(db, conversation_id)
    if not _is_participant(db, conversation_id, current_user.id):
        raise HTTPException(status_code=403, detail="You are not a participant in this conversation")
    conv.is_blocked = True
    db.commit()
    return {"blocked": True, "conversation_id": conversation_id}
