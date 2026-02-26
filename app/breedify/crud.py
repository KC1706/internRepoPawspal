from sqlalchemy.orm import Session, joinedload
from sqlalchemy import select
from uuid import UUID
from typing import Optional, List, Dict, Any, Tuple
from datetime import date, datetime, timezone
import logging

from geopy.distance import geodesic

from app.breedify.models import BreedingList
from app.breedify.schemas import BreedingListCreate, LocationPoint
from app.pet_owners.models import PetOwner as Pet

logger = logging.getLogger(__name__)

def _pref_to_db_value(pref: Optional[list[str] | str]) -> Optional[str]:
    """
    Store preferred_breeds as comma-separated string in DB.
    """
    if pref is None:
        return None
    if isinstance(pref, list):
        items = [str(x).strip() for x in pref if str(x).strip()]
        return ", ".join(items) if items else None
    s = str(pref).strip()
    return s or None


def _split_pref(pref) -> List[str]:
    """
    Normalize preferred_breeds into list[str].
    DB stores String(255) like: "Labrador, Beagle"
    """
    if pref is None:
        return []
    if isinstance(pref, list):
        return [str(x).strip() for x in pref if str(x).strip()]
    return [p.strip() for p in str(pref).split(",") if p.strip()]


def _age_months_from_dob(dob: Optional[date | datetime]) -> Optional[int]:
    if dob is None:
        return None
    dob_date = dob.date() if isinstance(dob, datetime) else dob
    today = datetime.now(timezone.utc).date()
    months = (today.year - dob_date.year) * 12 + (today.month - dob_date.month)
    if today.day < dob_date.day:
        months -= 1
    return max(months, 0)


def _age_compatible(finder_dob: Optional[date | datetime], candidate_dob: Optional[date | datetime]) -> bool:
    """
    Rule: within 12 months difference.
    """
    finder_age_months = _age_months_from_dob(finder_dob)
    candidate_age_months = _age_months_from_dob(candidate_dob)
    if finder_age_months is None or candidate_age_months is None:
        return False
    return abs(int(finder_age_months) - int(candidate_age_months)) <= 12


def _coords_from_row(row: BreedingList) -> Optional[tuple[float, float]]:
    """
    geopy expects (lat, lon)
    """
    if row.latitude is None or row.longitude is None:
        return None
    try:
        return (float(row.latitude), float(row.longitude))
    except (TypeError, ValueError):
        return None


def create_breeding_list(db: Session, owner_id: UUID, data: BreedingListCreate, image_path: Optional[str] = None) -> BreedingList:
    row = BreedingList(
        pet_id=data.pet_id,
        owner_id=owner_id,
        notes=data.notes or "", # Handle None notes
        preferred_breeds=_pref_to_db_value(data.preferred_breeds),
        vaccination_status=data.vaccination_status,
        latitude=(float(data.location.lat) if data.location else None),
        longitude=(float(data.location.lon) if data.location else None),
        image=image_path,
        is_active=True,
    )
    # Added error handling per review
    try:
        db.add(row)
        db.commit()
        db.refresh(row)
        
        # Reload with relationship for response schema
        stmt = select(BreedingList).options(joinedload(BreedingList.pet)).where(BreedingList.id == row.id)
        row = db.execute(stmt).scalars().first()
        
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to create breeding list: {e}")
        raise
    return row


def get_breeding_list_by_id(db: Session, breeding_id: UUID) -> Optional[BreedingList]:
    # Removed strict is_active check to handle deactivation properly in router if needed, 
    # but for simple 'get by id', it's better to return the object and let router decide logic.
    # But usually public view wants active only.
    # The review suggested removing is_active filter or renaming. 
    # Let's keep it simple: get object by ID regardless of status, helper function.
    stmt = select(BreedingList).options(joinedload(BreedingList.pet)).where(BreedingList.id == breeding_id)
    return db.execute(stmt).scalars().first()


def to_out_dict(row: BreedingList) -> dict:
    preferred = _split_pref(row.preferred_breeds) if row.preferred_breeds else None
    location = None
    if row.latitude is not None and row.longitude is not None:
        location = LocationPoint(lon=float(row.longitude), lat=float(row.latitude))

    # Helper to resolve pet details whether from Join or Lazy Load
    # We expect 'row' to be BreedingList, and hopefully it has 'pet' relationship loaded, 
    # OR we pass the pet object manually. 
    # Actually, for performance, we should probably update the queries to return (BreedingList, PetOwner).
    
    pet_obj = getattr(row, "pet", None)
    
    # Extract enriched data
    p_name = getattr(pet_obj, "name", None)
    p_breed = getattr(pet_obj, "breed", None)
    p_gender = getattr(pet_obj, "gender", None)
    p_image = getattr(pet_obj, "image_path", None)
    p_age = getattr(pet_obj, "age", None)

    return {
        "id": row.id,
        "pet_id": row.pet_id,
        "owner_id": row.owner_id,
        "notes": row.notes,
        "is_active": row.is_active,
        "preferred_breeds": preferred,
        "vaccination_status": row.vaccination_status,
        "location": location,
        "image": row.image,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
        # Enriched
        "pet_name": p_name,
        "pet_breed": p_breed,
        "pet_gender": p_gender,
        "pet_image": p_image,
        "pet_age": p_age
    }


def list_breeding_matches(
    db: Session,
    top_n: int = 20,
    finder: BreedingList | None = None,
    max_distance_km: Optional[float] = None,
) -> List[dict[str, Any]]:
    """
    Returns list of:
      {"row": BreedingList, "score": int, "distance_km": float|None, "reasons": [..]}
    NO-PostGIS: distance is computed in Python using geopy based on stored latitude/longitude.
    """
    if finder is None:
        return []

    # Finder pet details (from PetOwner table)
    finder_pet = db.execute(select(Pet).where(Pet.pet_id == finder.pet_id)).scalars().first()
    if not finder_pet:
        return []

    finder_breed = getattr(finder_pet, "breed", None)
    finder_species = getattr(finder_pet, "species", None)
    finder_gender = getattr(finder_pet, "gender", None)
    finder_dob = getattr(finder_pet, "dob", None)

    # Normalize preferences (kept for backward compatibility or if logic changes, but strict rules apply first)
    finder_prefs = set(b.lower() for b in _split_pref(finder.preferred_breeds))

    finder_coords = _coords_from_row(finder)
    finder_has_location = finder_coords is not None

    # 1. Base Query with Strict SQL Filters
    # Strict Rules:
    # - Same Species
    # - Same Breed
    # - Opposite Gender
    stmt = (
        select(BreedingList)
        .join(BreedingList.pet) # Explicit join to filter on PetOwner attributes
        .options(joinedload(BreedingList.pet))
        .where(BreedingList.is_active == True)
        .where(BreedingList.id != finder.id)
        .where(BreedingList.owner_id != finder.owner_id)
    )

    # Apply Strict Filters
    if finder_species:
         stmt = stmt.where(Pet.species == finder_species)
    
    if finder_breed:
         stmt = stmt.where(Pet.breed == finder_breed)

    if finder_gender:
        # Handle gender comparison (assuming string "Male"/"Female" or similar)
        # We want opposite.
        stmt = stmt.where(Pet.gender != finder_gender)

    # Execute query - this is now much smaller result set (O(1) with proper indexing on breed/species)
    candidates = db.execute(stmt).scalars().all()

    results: List[Dict[str, Any]] = []
    
    for candidate in candidates:
        # Distance calc
        distance_km: Optional[float] = None
        if finder_has_location:
            cand_coords = _coords_from_row(candidate)
            if cand_coords is not None:
                distance_km = float(geodesic(finder_coords, cand_coords).km)

        # Distance filter
        if max_distance_km is not None and distance_km is not None:
            if distance_km > float(max_distance_km):
                continue
        elif max_distance_km is not None and distance_km is None:
             continue

        candidate_pet = candidate.pet # Already joinedloaded
        if not candidate_pet: 
            continue

        candidate_breed = getattr(candidate_pet, "breed", None)
        candidate_dob = getattr(candidate_pet, "dob", None)

        score = 0
        reasons: List[str] = []

        # Scoring Logic (Refined)
        # Base score for matching strict criteria? 
        # Actually, if they are here, they ALREADY match breed/species/gender.
        # So we can give base points for that or just rely on other factors.
        
        # +30 for "Same Breed" is now guaranteed, but let's keep scoring for ranking relative to others
        # (Though all results will have same breed now).
        score += 30 
        reasons.append("same_breed(+30)")

        # +20 vaccinated
        if bool(candidate.vaccination_status):
            score += 20
            reasons.append("vaccinated(+20)")

        # +20 distance < 3km
        if distance_km is not None and distance_km < 3.0:
            score += 20
            reasons.append("distance<3km(+20)")

        # +10 age compatibility using DOB
        if _age_compatible(finder_dob, candidate_dob):
            score += 10
            reasons.append("age_compatible(+10)")
            
        results.append(
            {
                "row": candidate,
                "score": score,
                "distance_km": distance_km,
                "reasons": reasons,
            }
        )

    # Sort: score desc, then distance asc (None distances last)
    def _sort_key(x: Dict[str, Any]):
        dist = x["distance_km"]
        return (-int(x["score"]), float(dist if dist is not None else 1e9))

    results.sort(key=_sort_key)
    return results[: int(top_n)]

def get_active_breeding_list_by_pet_id(db: Session, pet_id: UUID) -> Optional[BreedingList]:
    """
    Returns the active BreedingList row for a given pet_id (if exists), else None.
    """
    stmt = (
        select(BreedingList)
        .where(BreedingList.pet_id == pet_id)
        .where(BreedingList.is_active.is_(True))
    )
    return db.execute(stmt).scalars().first()

def list_breeding_entries_by_owner(
    db: Session,
    owner_id: UUID,
    include_inactive: bool = False
):
    """
    Return breeding list entries for a given owner.
    By default returns only active entries; set include_inactive=True to return all.
    """
    # Eager load Pet relationship for performance
    # Note: We need to ensure relationship is defined in model or use join
    # Let's check model first. If not defined, we modify model.
    # Assuming we modify model next.
    stmt = (
        select(BreedingList)
        .options(joinedload(BreedingList.pet))
        .where(BreedingList.owner_id == owner_id)
    )

    if not include_inactive:
        stmt = stmt.where(BreedingList.is_active.is_(True))

    # optional: newest first
    stmt = stmt.order_by(BreedingList.created_at.desc())

    return db.execute(stmt).scalars().all()


def list_all_breeding_entries(
    db: Session,
    include_inactive: bool = False,
):
    """
    Admin helper: return all breeding list entries.
    by default returns only active entries; set include_inactive=True to return all.
    """
    from sqlalchemy.orm import joinedload
    stmt = select(BreedingList).options(joinedload(BreedingList.pet))

    if not include_inactive:
        stmt = stmt.where(BreedingList.is_active.is_(True))

    stmt = stmt.order_by(BreedingList.created_at.desc())

    rows = db.execute(stmt).scalars().all()
    return [to_out_dict(r) for r in rows]
    rows = db.execute(stmt).scalars().all()
    return [to_out_dict(r) for r in rows]

def list_public_breeding_entries(
    db: Session,
    skip: int = 0,
    limit: int = 50
) -> List[dict]:
    """
    Fetch all active breeding entries for public feed.
    - Optimized: Uses joinedload for single-query fetch.
    - Pagination: Supports skip/limit.
    """
    stmt = (
        select(BreedingList)
        .options(joinedload(BreedingList.pet))
        .where(BreedingList.is_active.is_(True))
        .order_by(BreedingList.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    
    rows = db.execute(stmt).scalars().all()
    return [to_out_dict(r) for r in rows]

def deactivate_breeding_list(db: Session, breeding_id: UUID) -> Optional[BreedingList]:
    row = get_breeding_list_by_id(db, breeding_id)
    if row:
        row.is_active = False 
        try:
            db.commit()
            db.refresh(row)
        except Exception as e:
            db.rollback()
            raise e
    return row


def delete_breeding_entry(db: Session, breeding_id: UUID) -> bool:
    row = get_breeding_list_by_id(db, breeding_id)
    if row:
        try:
            db.delete(row)
            db.commit()
            return True
        except Exception as e:
            db.rollback()
            raise e
    return False
