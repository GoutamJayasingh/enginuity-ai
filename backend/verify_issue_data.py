
import app.db.base_imports

from sqlalchemy import func
from app.db.session import SessionLocal
from app.models.issue import Issue


db = SessionLocal()

try:
    print("ISSUE DATA INSPECTION")
    print("=====================")

    print("\nTotal issues:", db.query(Issue).count())

    fields = {
        "Issue Types": Issue.issue_type,
        "Priorities": Issue.priority,
        "Statuses": Issue.status,
    }

    for label, column in fields.items():

        print(f"\n{label}:")

        results = (
            db.query(
                column,
                func.count(Issue.id)
            )
            .group_by(column)
            .all()
        )

        if not results:
            print("No records found.")
            continue

        for value, count in results:
            print(f"  {value!r}: {count}")

    print("\nIssue Records:")

    issues = db.query(Issue).order_by(Issue.id).all()

    for issue in issues:
        print({
            "id": issue.id,
            "title": issue.title,
            "issue_type": issue.issue_type,
            "priority": issue.priority,
            "status": issue.status,
            "sprint_id": issue.sprint_id,
            "created_at": (
                issue.created_at.isoformat()
                if issue.created_at else None
            ),
        })

finally:
    db.close()
