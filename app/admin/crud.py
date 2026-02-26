from sqlalchemy.orm import Session
from .models import Subscription as SubscriptionModel
from .schemas import SubscriptionCreate
from typing import List, Optional



def get_all_subscriptions(db: Session) -> List[SubscriptionModel]:
    return db.query(SubscriptionModel).all()


def create_subscription(db: Session, subscription: SubscriptionCreate) -> SubscriptionModel:
    db_subscription = SubscriptionModel(**subscription.dict())
    db.add(db_subscription)
    db.commit()
    db.refresh(db_subscription)
    return db_subscription


def update_subscription(db: Session, subscription_id: str, subscription: SubscriptionCreate) -> Optional[SubscriptionModel]:
    db_subscription = db.query(SubscriptionModel).filter(SubscriptionModel.id == subscription_id).first()
    if not db_subscription:
        return None
    for key, value in subscription.dict().items():
        setattr(db_subscription, key, value)
    db.commit()
    db.refresh(db_subscription)
    return db_subscription


def delete_subscription(db: Session, subscription_id: str) -> Optional[SubscriptionModel]:
    db_subscription = db.query(SubscriptionModel).filter(SubscriptionModel.id == subscription_id).first()
    if not db_subscription:
        return None
    db.delete(db_subscription)
    db.commit()
    return db_subscription
