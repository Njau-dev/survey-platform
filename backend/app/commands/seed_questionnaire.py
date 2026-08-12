import argparse
from importlib.resources import files
import logging

from sqlalchemy import func, select

from app.core.config import settings
from app.core.exceptions import SurveyError
from app.db.session import SessionLocal
from app.models.admin_user import AdminUser
from app.services.questionnaire_seed_service import seed_questionnaire


BUILT_IN_QUESTIONNAIRES = {
    "tvet_prime_customer_experience_2026": "tvet_prime_customer_experience_2026.json",
}


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Seed a built-in questionnaire as an editable draft.")
    result.add_argument("questionnaire", choices=sorted(BUILT_IN_QUESTIONNAIRES))
    result.add_argument("--admin-email", help="Active administrator who will own a newly created template.")
    result.add_argument("--dry-run", action="store_true", help="Build and validate the complete graph, then roll it back.")
    result.add_argument("--replace-editable", action="store_true", help="Explicitly replace an existing seeded template's editable content.")
    return result


def main() -> int:
    args = parser().parse_args()
    admin_email = (args.admin_email or settings.seed_admin_email or "").strip().lower()
    if not admin_email:
        parser().error("Provide --admin-email or configure SEED_ADMIN_EMAIL.")
    fixture = files("app.questionnaires").joinpath(BUILT_IN_QUESTIONNAIRES[args.questionnaire])
    with SessionLocal() as db:
        admin = db.scalar(select(AdminUser).where(func.lower(AdminUser.email) == admin_email, AdminUser.is_active.is_(True)))
        if admin is None:
            parser().error("The questionnaire owner must be an active administrator.")
        try:
            result = seed_questionnaire(
                db,
                fixture_path=fixture,
                admin_id=admin.id,
                dry_run=args.dry_run,
                replace_editable=args.replace_editable,
            )
        except SurveyError as exc:
            logging.getLogger(__name__).error("Questionnaire seed failed", extra={"error_code": exc.code})
            print(f"ERROR [{exc.code}]: {exc.message}")
            if exc.details:
                for detail in exc.details:
                    print(f"- {detail.get('code', 'invalid')}: {detail.get('message', 'Invalid questionnaire content')}")
            return 1
    print(f"Questionnaire seed {result.action}: {result.seed_key}")
    print(f"Sections: {result.section_count}; questions: {result.question_count}; source hash: {result.source_hash}")
    if result.template_id is not None:
        print(f"Preview: /templates/{result.template_id}/preview")
        print(f"Builder: /templates/{result.template_id}/builder")
        print(f"Review and version: /templates/{result.template_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
