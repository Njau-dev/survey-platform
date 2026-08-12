from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.schemas.question_rule import QuestionRuleUpdate
from app.schemas.survey_question import RevisionRequest
from app.schemas.survey_template import TemplateResponse
from app.services.rule_engine import delete_rule, update_rule
from app.services.template_service import read_template
from app.services.audit_service import audit_actor


router = APIRouter(prefix="/rules", tags=["admin survey builder"], dependencies=[Depends(get_current_admin_user)])


@router.patch("/{rule_id}", response_model=TemplateResponse)
def patch_rule(rule_id: int, payload: QuestionRuleUpdate, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    template = update_rule(db, rule_id, payload, actor=audit_actor(admin, request.state.request_id))
    return TemplateResponse(data=read_template(db, template.id), request_id=request.state.request_id)


@router.delete("/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_rule(rule_id: int, payload: RevisionRequest, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    delete_rule(db, rule_id, expected_revision=payload.expected_revision, actor=audit_actor(admin, request.state.request_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
