from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
import hashlib
import json
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import delete, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import SurveyError
from app.core.survey import SCALE_OPTIONS, QuestionType, ScaleKind
from app.models.matrix_row import MatrixRow
from app.models.question_option import QuestionOption
from app.models.question_role_visibility import QuestionRoleVisibility
from app.models.question_rule import QuestionRule
from app.models.section_role_visibility import SectionRoleVisibility
from app.models.survey_content_set import SurveyContentSet
from app.models.survey_question import SurveyQuestion
from app.models.survey_section import SurveySection
from app.models.survey_template import SurveyTemplate
from app.schemas.questionnaire_seed import QuestionnaireSeed, SeedOption, SeedQuestion
from app.services.survey_validation import validate_content_set


PREDEFINED_SCALE_KINDS = {
    QuestionType.AGREEMENT_SCALE: ScaleKind.AGREEMENT,
    QuestionType.SATISFACTION_SCALE: ScaleKind.SATISFACTION,
    QuestionType.EASE_SCALE: ScaleKind.EASE,
    QuestionType.FREQUENCY_SCALE: ScaleKind.FREQUENCY,
    QuestionType.LIKELIHOOD_SCALE: ScaleKind.LIKELIHOOD,
}


@dataclass(frozen=True)
class QuestionnaireSeedResult:
    action: str
    seed_key: str
    source_hash: str
    template_id: int | None
    revision: int | None
    section_count: int
    question_count: int


def load_questionnaire_seed(path: Path) -> tuple[QuestionnaireSeed, str]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        seed = QuestionnaireSeed.model_validate(raw)
    except (OSError, json.JSONDecodeError, ValidationError) as exc:
        raise SurveyError("questionnaire_seed_invalid", f"Questionnaire seed is invalid: {exc}", 422) from None
    canonical = json.dumps(seed.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return seed, hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _clear_editable_content(db: Session, content_set: SurveyContentSet) -> None:
    content_set_id = content_set.id
    question_ids = select(SurveyQuestion.id).where(SurveyQuestion.content_set_id == content_set_id)
    section_ids = select(SurveySection.id).where(SurveySection.content_set_id == content_set_id)
    db.execute(delete(QuestionRule).where(QuestionRule.content_set_id == content_set_id))
    db.execute(delete(QuestionRoleVisibility).where(QuestionRoleVisibility.question_id.in_(question_ids)))
    db.execute(delete(SectionRoleVisibility).where(SectionRoleVisibility.section_id.in_(section_ids)))
    db.execute(update(QuestionOption).where(QuestionOption.content_set_id == content_set_id).values(source_option_id=None))
    db.execute(delete(QuestionOption).where(QuestionOption.content_set_id == content_set_id))
    db.execute(delete(MatrixRow).where(MatrixRow.content_set_id == content_set_id))
    db.execute(update(SurveyQuestion).where(SurveyQuestion.content_set_id == content_set_id).values(option_filter_source_question_id=None))
    db.execute(delete(SurveyQuestion).where(SurveyQuestion.content_set_id == content_set_id))
    db.execute(delete(SurveySection).where(SurveySection.content_set_id == content_set_id))


def _options_for(question: SeedQuestion, seed: QuestionnaireSeed) -> list[SeedOption]:
    if question.options:
        return question.options
    if question.option_set:
        return [
            option.model_copy(update={"key": f"{question.key}__{option.key}"})
            for option in seed.option_sets[question.option_set]
        ]
    scale_kind = PREDEFINED_SCALE_KINDS.get(question.question_type)
    if question.question_type == QuestionType.MATRIX:
        scale_kind = question.scale_kind
    labels = SCALE_OPTIONS.get(scale_kind) if scale_kind else None
    if not labels:
        return []
    return [
        SeedOption(key=f"{question.key}_scale_{position}", label=label, score=position)
        for position, label in enumerate(labels, start=1)
    ]


def _populate_content(db: Session, content_set: SurveyContentSet, seed: QuestionnaireSeed) -> None:
    section_ids: dict[str, int] = {}
    question_ids: dict[str, int] = {}
    option_ids: dict[str, int] = {}
    question_seeds: list[SeedQuestion] = []

    for section_position, section_seed in enumerate(seed.sections, start=1):
        section = SurveySection(
            content_set_id=content_set.id,
            title=section_seed.title.strip(),
            description=section_seed.description.strip() if section_seed.description else None,
            position=section_position,
        )
        db.add(section)
        db.flush()
        section_ids[section_seed.key] = section.id
        for role in section_seed.roles:
            db.add(SectionRoleVisibility(section_id=section.id, role=role.value))

        for question_position, question_seed in enumerate(section_seed.questions, start=1):
            scale_kind = question_seed.scale_kind
            if question_seed.question_type in PREDEFINED_SCALE_KINDS:
                scale_kind = PREDEFINED_SCALE_KINDS[question_seed.question_type]
            question = SurveyQuestion(
                content_set_id=content_set.id,
                section_id=section.id,
                code=question_seed.code,
                question_type=question_seed.question_type.value,
                prompt=question_seed.prompt.strip(),
                is_required=question_seed.is_required,
                comments_enabled=question_seed.comments_enabled,
                comments_prompt=(question_seed.comments_prompt or "Optional comment").strip() if question_seed.comments_enabled else None,
                min_choices=question_seed.min_choices,
                max_choices=question_seed.max_choices,
                max_length=question_seed.max_length,
                scale_kind=scale_kind.value if scale_kind else None,
                position=question_position,
            )
            db.add(question)
            db.flush()
            question_ids[question_seed.key] = question.id
            question_seeds.append(question_seed)
            for role in question_seed.roles:
                db.add(QuestionRoleVisibility(question_id=question.id, role=role.value))
            for row_position, row_seed in enumerate(question_seed.matrix_rows, start=1):
                db.add(MatrixRow(
                    content_set_id=content_set.id,
                    question_id=question.id,
                    code=row_seed.code,
                    label=row_seed.label.strip(),
                    position=row_position,
                ))

    for question_seed in question_seeds:
        question_id = question_ids[question_seed.key]
        for option_position, option_seed in enumerate(_options_for(question_seed, seed), start=1):
            option = QuestionOption(
                content_set_id=content_set.id,
                question_id=question_id,
                label=option_seed.label.strip(),
                score=option_seed.score,
                is_exclusion_option=option_seed.is_exclusion_option,
                position=option_position,
            )
            db.add(option)
            db.flush()
            option_ids[option_seed.key] = option.id

    for question_seed in question_seeds:
        question = db.get(SurveyQuestion, question_ids[question_seed.key])
        if question_seed.option_filter_source_key:
            question.option_filter_source_question_id = question_ids[question_seed.option_filter_source_key]
        for option_seed in _options_for(question_seed, seed):
            if option_seed.source_option_key:
                db.get(QuestionOption, option_ids[option_seed.key]).source_option_id = option_ids[option_seed.source_option_key]

    for rule_position, rule_seed in enumerate(seed.rules, start=1):
        db.add(QuestionRule(
            content_set_id=content_set.id,
            source_question_id=question_ids[rule_seed.source_question_key],
            operator=rule_seed.operator.value,
            comparison_option_id=option_ids.get(rule_seed.comparison_option_key) if rule_seed.comparison_option_key else None,
            comparison_value=rule_seed.comparison_value.strip() if rule_seed.comparison_value else None,
            action=rule_seed.action.value,
            target_question_id=question_ids.get(rule_seed.target_question_key) if rule_seed.target_question_key else None,
            target_section_id=section_ids.get(rule_seed.target_section_key) if rule_seed.target_section_key else None,
            position=rule_position,
        ))
    db.flush()


def seed_questionnaire(
    db: Session,
    *,
    fixture_path: Path,
    admin_id: int,
    dry_run: bool = False,
    replace_editable: bool = False,
) -> QuestionnaireSeedResult:
    seed, source_hash = load_questionnaire_seed(fixture_path)
    section_count = len(seed.sections)
    question_count = sum(len(section.questions) for section in seed.sections)
    existing = db.scalar(select(SurveyTemplate).where(SurveyTemplate.seed_key == seed.seed_key).with_for_update())
    if existing and existing.seed_source_hash == source_hash:
        db.rollback()
        return QuestionnaireSeedResult("unchanged", seed.seed_key, source_hash, existing.id, existing.revision, section_count, question_count)
    if existing and not replace_editable:
        db.rollback()
        raise SurveyError(
            "questionnaire_seed_changed",
            "This questionnaire was already seeded from different content. Review it and rerun with --replace-editable if replacement is intentional.",
            409,
        )

    try:
        if existing:
            template = existing
            content_set = db.scalar(select(SurveyContentSet).where(SurveyContentSet.editable_template_id == template.id))
            if content_set is None:
                raise SurveyError("template_definition_missing", "The seeded template has no editable content set.", 500)
            _clear_editable_content(db, content_set)
            template.name = seed.name.strip()
            template.description = seed.description.strip() if seed.description else None
            template.status = "draft"
            template.revision += 1
            action = "replaced"
        else:
            template = SurveyTemplate(
                name=seed.name.strip(),
                description=seed.description.strip() if seed.description else None,
                status="draft",
                revision=1,
                seed_key=seed.seed_key,
                created_by_admin_id=admin_id,
            )
            db.add(template)
            db.flush()
            content_set = SurveyContentSet(editable_template_id=template.id)
            db.add(content_set)
            db.flush()
            action = "created"

        _populate_content(db, content_set, seed)
        validation = validate_content_set(db, content_set.id)
        if not validation.valid:
            raise SurveyError(
                "questionnaire_seed_validation_failed",
                "The questionnaire fixture failed survey validation.",
                422,
                validation.errors,
            )
        template.seed_key = seed.seed_key
        template.seed_source_hash = source_hash
        template.seeded_at = datetime.now(UTC)
        db.flush()
        template_id = template.id
        revision = template.revision
        if dry_run:
            db.rollback()
            action = "validated"
            template_id = None
            revision = None
        else:
            db.commit()
        return QuestionnaireSeedResult(action, seed.seed_key, source_hash, template_id, revision, section_count, question_count)
    except SurveyError:
        db.rollback()
        raise
    except SQLAlchemyError:
        db.rollback()
        raise SurveyError("questionnaire_seed_failed", "The questionnaire could not be seeded.", 500) from None
