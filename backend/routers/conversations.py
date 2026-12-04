"""FastAPI routes for persistent student-owned AI Tutor conversations and messages."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.student import Student
from backend.schemas.conversation import (
    ChatMessageResponse,
    ConversationCreateRequest,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationSummaryResponse,
    ConversationUpdateRequest,
)
from backend.services.conversation_service import (
    create_conversation,
    delete_conversation,
    get_conversation_detail,
    list_conversation_messages,
    list_student_conversations,
    update_conversation,
)
from backend.utils.dependencies import get_current_student

router = APIRouter(prefix="/api/conversations", tags=["Conversations"])


@router.get("", response_model=ConversationListResponse)
def get_conversations(
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> ConversationListResponse:
    """List conversations owned by the authenticated student."""
    return list_student_conversations(db=db, student=current_student)


@router.post(
    "",
    response_model=ConversationDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_conversation(
    payload: ConversationCreateRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> ConversationDetailResponse:
    """Create a new AI Tutor conversation."""
    return create_conversation(db=db, student=current_student, payload=payload)


@router.get("/{conversation_id}", response_model=ConversationDetailResponse)
def get_single_conversation(
    conversation_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> ConversationDetailResponse:
    """Load full conversation history and validated citations."""
    return get_conversation_detail(
        db=db,
        student=current_student,
        conversation_id=conversation_id,
    )


@router.patch("/{conversation_id}", response_model=ConversationSummaryResponse)
def patch_conversation(
    conversation_id: int,
    payload: ConversationUpdateRequest,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> ConversationSummaryResponse:
    """Rename or update default scope/mode settings on an owned conversation."""
    return update_conversation(
        db=db,
        student=current_student,
        conversation_id=conversation_id,
        payload=payload,
    )


@router.delete("/{conversation_id}")
def remove_conversation(
    conversation_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> dict[str, str | int]:
    """Delete an owned conversation along with its messages and citations."""
    return delete_conversation(
        db=db,
        student=current_student,
        conversation_id=conversation_id,
    )


@router.get("/{conversation_id}/messages", response_model=list[ChatMessageResponse])
def get_conversation_messages(
    conversation_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> list[ChatMessageResponse]:
    """Return ordered messages and citations for an owned conversation."""
    return list_conversation_messages(
        db=db,
        student=current_student,
        conversation_id=conversation_id,
    )
