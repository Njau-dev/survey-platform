from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.schemas.question_option import MatrixRowCreate, QuestionOptionCreate
from app.schemas.question_rule import QuestionRuleCreate
from app.schemas.survey_question import MoveRequest, QuestionUpdate, RevisionRequest
from app.schemas.survey_template import TemplateResponse
from app.services.builder_service import create_matrix_row, create_option, delete_question, duplicate_question, move_question, update_question
from app.services.rule_engine import create_rule
from app.services.template_service import read_template
from app.services.audit_service import audit_actor


router = APIRouter(prefix="/questions", tags=["admin survey builder"], dependencies=[Depends(get_current_admin_user)])


def _response(db: Session, template_id: int, request: Request):
    return TemplateResponse(data=read_template(db, template_id), request_id=request.state.request_id)


@router.patch("/{question_id}", response_model=TemplateResponse)
def patch_question(question_id: int, payload: QuestionUpdate, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    template = update_question(db, question_id, payload, actor=audit_actor(admin, request.state.request_id))
    return _response(db, template.id, request)


@router.delete("/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_question(question_id: int, payload: RevisionRequest, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    delete_question(db, question_id, payload, actor=audit_actor(admin, request.state.request_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{question_id}/move", response_model=TemplateResponse)
def reorder_question(question_id: int, payload: MoveRequest, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    template = move_question(db, question_id, payload, actor=audit_actor(admin, request.state.request_id))
    return _response(db, template.id, request)


@router.post("/{question_id}/duplicate", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
def copy_question(question_id: int, payload: RevisionRequest, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    template = duplicate_question(db, question_id, expected_revision=payload.expected_revision, actor=audit_actor(admin, request.state.request_id))
    return _response(db, template.id, request)


@router.post("/{question_id}/options", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
def add_option(question_id: int, payload: QuestionOptionCreate, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    template = create_option(db, question_id, payload, actor=audit_actor(admin, request.state.request_id))
    return _response(db, template.id, request)


@router.post("/{question_id}/matrix-rows", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
def add_matrix_row(question_id: int, payload: MatrixRowCreate, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    template = create_matrix_row(db, question_id, payload, actor=audit_actor(admin, request.state.request_id))
    return _response(db, template.id, request)


@router.post("/{question_id}/rules", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
def add_rule(question_id: int, payload: QuestionRuleCreate, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    template = create_rule(db, question_id, payload, actor=audit_actor(admin, request.state.request_id))
    return _response(db, template.id, request)
