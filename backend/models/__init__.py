"""SQLAlchemy ORM models package."""

from backend.models.academic_goal import AcademicGoal
from backend.models.assessment import AssessmentResponse, AssessmentResult, AssessmentSession
from backend.models.conversation import ChatConversation, ChatMessage, MessageCitation
from backend.models.document import Document
from backend.models.document_chunk import DocumentChunk
from backend.models.learning_resource import LearningResource, ResourceRecommendation, SavedResource
from backend.models.mentor import MentorRecommendationLog, StudentCheckIn
from backend.models.practice import PracticeQuestion, PracticeResponse, PracticeSession
from backend.models.question import Question
from backend.models.recommendation import LearningRecommendation
from backend.models.reminder import StudyReminder
from backend.models.revision import RevisionHistory, RevisionSchedule
from backend.models.student import Student, StudentProfile
from backend.models.study_plan import StudyAvailability, StudyPlan, StudyPlanActivity
from backend.models.study_session import StudySession
from backend.models.subject import Subject, Topic
from backend.models.token import RevokedToken
from backend.models.tutor_feedback import LearningInteraction, TutorFeedback
from backend.models.vector_index import VectorIndexMetadata

__all__ = [
    "AcademicGoal",
    "AssessmentResponse",
    "AssessmentResult",
    "AssessmentSession",
    "ChatConversation",
    "ChatMessage",
    "Document",
    "DocumentChunk",
    "LearningInteraction",
    "LearningRecommendation",
    "LearningResource",
    "MentorRecommendationLog",
    "MessageCitation",
    "PracticeQuestion",
    "PracticeResponse",
    "PracticeSession",
    "Question",
    "ResourceRecommendation",
    "RevokedToken",
    "RevisionHistory",
    "RevisionSchedule",
    "SavedResource",
    "Student",
    "StudentCheckIn",
    "StudentProfile",
    "StudyAvailability",
    "StudyPlan",
    "StudyPlanActivity",
    "StudyReminder",
    "StudySession",
    "Subject",
    "Topic",
    "TutorFeedback",
    "VectorIndexMetadata",
]
