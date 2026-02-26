from typing import List
from pydantic import BaseModel
import enum

class BillingType(str, enum.Enum):
	monthly = "monthly"
	annually = "annually"

class SubscriptionBase(BaseModel):
	name: str
	price: float
	billing: BillingType
	features: List[str]

class SubscriptionCreate(SubscriptionBase):
	pass

class Subscription(SubscriptionBase):
	id: str  # UUID as string
	model_config = {
		"from_attributes": True
	}
