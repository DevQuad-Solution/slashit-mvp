"""Bootstrap script for SlashIt MVP.

Seeds only real foundational configuration (OAU campus, Rice product shell, and
an optional admin account when INITIAL_ADMIN_EMAIL / INITIAL_ADMIN_PASSWORD are set).
Does NOT create fake students, fake supplier quotations, fake prices, or fake transactions.
"""
from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.entities import Campus, Product, User
from app.models.enums import AccountStatus, EntityStatus, UserRole


def seed_foundations() -> None:
    db = SessionLocal()
    try:
        oau = db.query(Campus).filter(Campus.code == "OAU").first()
        if not oau:
            oau = Campus(
                name="Obafemi Awolowo University (OAU)",
                code="OAU",
                city="Ile-Ife",
                state="Osun",
                status=EntityStatus.ACTIVE,
            )
            db.add(oau)
            db.flush()
            print("Created campus: Obafemi Awolowo University (OAU)")

        rice = db.query(Product).filter(Product.name == "Rice").first()
        if not rice:
            rice = Product(
                name="Rice",
                description=(
                    "Pooled wholesale rice procurement for OAU students. "
                    "Exact grade, supplier details, and final unit price are confirmed per cycle once "
                    "supplier quotations are reviewed."
                ),
                category="Grains",
                default_unit="kg",
                status=EntityStatus.ACTIVE,
            )
            db.add(rice)
            db.flush()
            print("Created product: Rice (kg)")

        if settings.INITIAL_ADMIN_EMAIL and settings.INITIAL_ADMIN_PASSWORD:
            existing_admin = (
                db.query(User).filter(User.email == settings.INITIAL_ADMIN_EMAIL.lower()).first()
            )
            if not existing_admin:
                admin = User(
                    full_name=settings.INITIAL_ADMIN_NAME,
                    email=settings.INITIAL_ADMIN_EMAIL.lower(),
                    phone=settings.INITIAL_ADMIN_PHONE or "08000000000",
                    password_hash=hash_password(settings.INITIAL_ADMIN_PASSWORD),
                    role=UserRole.ADMIN,
                    campus_id=oau.id,
                    account_status=AccountStatus.ACTIVE,
                )
                db.add(admin)
                print(f"Created initial admin account: {admin.email}")

        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    seed_foundations()
