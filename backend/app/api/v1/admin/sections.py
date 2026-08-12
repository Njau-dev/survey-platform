from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.schemas.survey_question import MoveRequest, QuestionCreate, RevisionRequest
from app.schemas.survey_section import SectionUpdate
from app.schemas.survey_template import TemplateResponse
from app.services.builder_service import create_question, delete_section, move_section, update_section
from app.services.template_service import read_template
from app.services.audit_service import audit_actor


router = APIRouter(prefix="/sections", tags=["admin survey builder"], dependencies=[Depends(get_current_admin_user)])


def _response(db: Session, template_id: int, request: Request):
    return TemplateResponse(data=read_template(db, template_id), request_id=request.state.request_id)


@router.patch("/{section_id}", response_model=TemplateResponse)
def patch_section(section_id: int, payload: SectionUpdate, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    template = update_section(db, section_id, payload, actor=audit_actor(admin, request.state.request_id))
    return _response(db, template.id, request)


@router.delete("/{section_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_section(section_id: int, payload: RevisionRequest, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    delete_section(db, section_id, payload, actor=audit_actor(admin, request.state.request_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{section_id}/move", response_model=TemplateResponse)
def reorder_section(section_id: int, payload: MoveRequest, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    template = move_section(db, section_id, payload, actor=audit_actor(admin, request.state.request_id))
    return _response(db, template.id, request)


@router.post("/{section_id}/questions", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
def add_question(section_id: int, payload: QuestionCreate, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    template = create_question(db, section_id, payload, actor=audit_actor(admin, request.state.request_id))
    return _response(db, template.id, request)
