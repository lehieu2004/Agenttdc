from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Agent, Department, User, UserRole
from app.db.session import Base, SessionLocal, engine
from app.market.catalog import sync_catalog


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

        fin = db.scalar(select(Department).where(Department.code == "FIN_INTEL"))
        if fin is None:
            fin = Department(code="FIN_INTEL", name="Financial Intelligence")
            db.add(fin)
            db.flush()

        baseline_users = [
            ("admin", "Human Director", UserRole.HUMAN_DIRECTOR.value, None),
            ("sysadmin", "System Admin", UserRole.SYSTEM_ADMIN.value, None),
            ("media_agent", "Media Production Agent", UserRole.AGENT_SERVICE.value, dept.id),
            ("market_data_agent", "Agent Dữ liệu thị trường", UserRole.MARKET_DATA_AGENT.value, fin.id),
            ("qc_agent", "Agent Kiểm duyệt", UserRole.QC_AGENT.value, dept.id),
            ("learning_agent", "Agent Học hỏi", UserRole.LEARNING_AGENT.value, dept.id),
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
            ("ai_controller_qc", "Agent Kiểm duyệt (Agent D)",
             "Kiểm video trước khi tới Director: kỹ thuật, khớp kịch bản đã duyệt, số liệu, câu cấm, cảnh gốc; "
             "ghi phiếu, không tự duyệt (ADR-0013)"),
        ]
        baseline_agents = [(code, name, desc, dept.id) for code, name, desc in baseline_agents]
        baseline_agents.append(
            ("content_editor", "Agent Biên tập nội dung (Agent B)",
             "Ý tưởng tuần và kịch bản video; không tự duyệt (ADR-0011)", dept.id)
        )
        baseline_agents.append(
            ("video_editor", "Agent Dựng video (Agent C)",
             "Dựng cảnh quay thật của Director: cắt, làm sạch giọng, phụ đề theo kịch bản đã duyệt; "
             "không tự duyệt (ADR-0012)", dept.id)
        )
        baseline_agents.append(
            ("market_data_agent", "Agent Dữ liệu thị trường (Agent A)",
             "Thu thập, xác minh số liệu hàng hóa; bản tin thị trường tuần (ADR-0010)", fin.id)
        )
        baseline_agents.append(
            ("learning_agent", "Agent Học hỏi (Agent E)",
             "Học từ lần sửa của Director, số liệu xem và kênh khác; chỉ đề xuất quy tắc, "
             "không tự xác nhận (ADR-0014)", dept.id)
        )
        for code, name, desc, dept_id in baseline_agents:
            if db.scalar(select(Agent).where(Agent.code == code)) is None:
                db.add(
                    Agent(
                        code=code,
                        name=name,
                        department_id=dept_id,
                        role_description=desc,
                        can_approve=False,
                    )
                )

        qc = db.scalar(select(Agent).where(Agent.code == "ai_controller_qc"))
        if qc is not None and qc.name == "AI Controller (Media QC)":
            qc.name, qc.role_description = next((n, d) for c, n, d, _ in baseline_agents if c == "ai_controller_qc")

        db.commit()
        sync_catalog(db)
        return created_ids
    finally:
        db.close()


if __name__ == "__main__":
    print(init_and_seed())
