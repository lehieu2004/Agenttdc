from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Agent, Department, User, UserRole
from app.db.session import Base, SessionLocal, engine


def init_and_seed() -> dict[str, str]:
    """Create tables if needed and seed baseline department, roles, and agents idempotently."""
    Base.metadata.create_all(bind=engine)
    db: Session = SessionLocal()
    try:
        dept = db.scalar(select(Department).where(Department.code == "MEDIA"))
        if dept is None:
            dept = Department(code="MEDIA", name="Media Production")
            db.add(dept)
            db.flush()

        baseline_users = [
            ("director", "Human Director", UserRole.HUMAN_DIRECTOR.value, None),
            ("sysadmin", "System Admin", UserRole.SYSTEM_ADMIN.value, None),
            ("media_agent", "Media Production Agent", UserRole.AGENT_SERVICE.value, dept.id),
        ]
        created_ids: dict[str, str] = {"department_media_id": dept.id}
        for username, display_name, role, dept_id in baseline_users:
            user = db.scalar(select(User).where(User.username == username))
            if user is None:
                user = User(
                    username=username,
                    display_name=display_name,
                    role=role,
                    department_id=dept_id,
                )
                db.add(user)
                db.flush()
            created_ids[username] = user.id

        baseline_agents = [
            ("media_strategist", "Media Strategist & Script Agent", "Sinh Brief, Kịch bản & Storyboard"),
            ("media_producer", "Media Production Worker", "Render hình ảnh/video bằng Pillow & FFmpeg"),
            ("ai_controller_qc", "AI Controller (Media QC)", "Kiểm tra thông số kỹ thuật qua FFprobe"),
        ]
        for code, name, desc in baseline_agents:
            if db.scalar(select(Agent).where(Agent.code == code)) is None:
                db.add(
                    Agent(
                        code=code,
                        name=name,
                        department_id=dept.id,
                        role_description=desc,
                        can_approve=False,
                    )
                )

        db.commit()
        return created_ids
    finally:
        db.close()


if __name__ == "__main__":
    print(init_and_seed())
