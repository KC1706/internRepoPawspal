from . import models, schemas
from sqlalchemy.orm import Session 
from collections import defaultdict

def create_team(db: Session, team: schemas.TeamCreate):
    db_team = models.Team(
        name=team.name,
        position=team.position,
        section=team.section,
        linkedin_url=str(team.linkedin_url),
        image_path=team.image_path
    )
    db.add(db_team)
    db.commit()
    db.refresh(db_team)
    return db_team

def get_teams_grouped_by_section(db: Session):
    teams = (
        db.query(models.Team)
        .order_by(models.Team.section, models.Team.created_at.desc())
        .all()
    )

    grouped = defaultdict(list)
    for team in teams:
        section_key = team.section.value if hasattr(team.section, "value") else str(team.section)
        grouped[section_key].append(team)

    return dict(grouped)
    

def get_team_by_id(db: Session, team_id: str):
    return db.query(models.Team).filter(models.Team.id == team_id).first()

def update_team(db: Session, db_team: models.Team, team_update: schemas.TeamUpdate):
    update_data = team_update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_team, key, value)
    db.commit()
    db.refresh(db_team)
    return db_team