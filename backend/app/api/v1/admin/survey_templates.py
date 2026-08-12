from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user
from app.core.survey import TemplateStatus
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.schemas.survey_section import SectionCreate
from app.schemas.survey_template import (
    TemplateCreate, TemplateDuplicateRequest, TemplateListResponse, TemplateResponse,
    TemplateSummary, TemplateUpdate, ValidationData, ValidationIssue, ValidationResponse,
)
from app.schemas.survey_version import PreviewData, PreviewRequest, PreviewResponse, VersionCreate, VersionListResponse, VersionRead, VersionResponse, VersionSummary
from app.services.builder_service import create_section
from app.services.rule_engine import evaluate_visibility, validate_rules
from app.services.survey_validation import validate_content_set
from app.services.template_service import (
    create_template, delete_template, duplicate_template, editable_content_set,
    list_templates, read_template, update_template,
)
from app.services.version_service import create_version, list_versions, read_version
from app.services.audit_service import audit_actor


router = APIRouter(
    prefix="/survey-templates", tags=["admin survey builder"],
    dependencies=[Depends(get_current_admin_user)],
)


@router.get("", response_model=TemplateListResponse)
def template_index(request: Request, search: str | None = None, status_filter: TemplateStatus | None = Query(default=None, alias="status"), db: Session = Depends(get_db)):
    records = list_templates(db, search=search, status=status_filter.value if status_filter else None)
    return TemplateListResponse(data=[TemplateSummary.model_validate(item) for item in records], request_id=request.state.request_id)


@router.post("", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
def template_create(payload: TemplateCreate, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    template = create_template(db, name=payload.name, description=payload.description, admin_id=admin.id, actor=audit_actor(admin, request.state.request_id))
    return TemplateResponse(data=read_template(db, template.id), request_id=request.state.request_id)


@router.get("/{template_id}", response_model=TemplateResponse)
def template_detail(template_id: int, request: Request, db: Session = Depends(get_db)):
    return TemplateResponse(data=read_template(db, template_id), request_id=request.state.request_id)


@router.patch("/{template_id}", response_model=TemplateResponse)
def template_patch(template_id: int, payload: TemplateUpdate, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    update_template(db, template_id, payload, actor=audit_actor(admin, request.state.request_id))
    return TemplateResponse(data=read_template(db, template_id), request_id=request.state.request_id)


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
def template_delete(template_id: int, expected_revision: int, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    delete_template(db, template_id, expected_revision=expected_revision, actor=audit_actor(admin, request.state.request_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{template_id}/duplicate", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
def template_duplicate(template_id: int, payload: TemplateDuplicateRequest, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    copied = duplicate_template(db, template_id, name=payload.name, expected_revision=payload.expected_revision, admin_id=admin.id, actor=audit_actor(admin, request.state.request_id))
    return TemplateResponse(data=read_template(db, copied.id), request_id=request.state.request_id)


@router.post("/{template_id}/sections", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
def section_create(
    template_id: int,
    payload: SectionCreate,
    request: Request,
    admin: AdminUser = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    create_section(db, template_id, payload, actor=audit_actor(admin, request.state.request_id))
    return TemplateResponse(data=read_template(db, template_id), request_id=request.state.request_id)


def _validation_response(request: Request, result) -> ValidationResponse:
    return ValidationResponse(
        data=ValidationData(
            valid=result.valid,
            errors=[ValidationIssue(**item) for item in result.errors],
            warnings=[ValidationIssue(**item) for item in result.warnings],
        ),
        request_id=request.state.request_id,
    )


@router.post("/{template_id}/validate", response_model=ValidationResponse)
def template_validate(template_id: int, request: Request, db: Session = Depends(get_db)):
    content_set = editable_content_set(db, template_id)
    return _validation_response(request, validate_content_set(db, content_set.id))


@router.post("/{template_id}/validate-rules", response_model=ValidationResponse)
def rules_validate(template_id: int, request: Request, db: Session = Depends(get_db)):
    content_set = editable_content_set(db, template_id)
    errors = validate_rules(db, content_set.id)
    class Result:
        valid = not errors
        warnings = []
    Result.errors = errors
    return _validation_response(request, Result)


@router.post("/{template_id}/preview", response_model=PreviewResponse)
def template_preview(template_id: int, payload: PreviewRequest, request: Request, db: Session = Depends(get_db)):
    content_set = editable_content_set(db, template_id)
    result = evaluate_visibility(db, content_set.id, role=payload.role, answers=payload.answers)
    return PreviewResponse(data=PreviewData(visible_section_ids=result.visible_section_ids, visible_question_ids=result.visible_question_ids, available_option_ids=result.available_option_ids), request_id=request.state.request_id)


@router.get("/{template_id}/versions", response_model=VersionListResponse)
def template_versions(template_id: int, request: Request, db: Session = Depends(get_db)):
    return VersionListResponse(data=[VersionSummary.model_validate(item) for item in list_versions(db, template_id=template_id)], request_id=request.state.request_id)


@router.post("/{template_id}/versions", response_model=VersionResponse, status_code=status.HTTP_201_CREATED)
def version_create(template_id: int, payload: VersionCreate, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    version = create_version(db, template_id, version_label=payload.version_label, expected_revision=payload.expected_revision, admin_id=admin.id, actor=audit_actor(admin, request.state.request_id))
    record, definition = read_version(db, version.id)
    return VersionResponse(data=VersionRead(**VersionSummary.model_validate(record).model_dump(), definition=definition), request_id=request.state.request_id)
