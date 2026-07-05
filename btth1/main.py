from enum import Enum
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

app = FastAPI(title="Carrier & Shipment Dispatch API")


# ---------- Enums ----------

class CarrierStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    SUSPENDED = "SUSPENDED"


class Shift(str, Enum):
    MORNING = "MORNING"
    AFTERNOON = "AFTERNOON"
    NIGHT = "NIGHT"


# ---------- Schemas ----------

class CarrierBase(BaseModel):
    code: str
    name: str = Field(min_length=3)
    max_weight_capacity: int = Field(gt=0)
    status: CarrierStatus

    @field_validator("code")
    @classmethod
    def code_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("code must not be empty")
        return v


class CarrierCreate(CarrierBase):
    pass


class CarrierUpdate(CarrierBase):
    pass


class Carrier(CarrierBase):
    id: int


class ShipmentBase(BaseModel):
    carrier_id: int
    order_reference: str
    total_weight: int = Field(gt=0)
    dispatch_date: str
    shift: Shift


class ShipmentCreate(ShipmentBase):
    pass


class Shipment(ShipmentBase):
    id: int


# ---------- In-memory data ----------

carriers: list[dict] = [
    {"id": 1, "code": "GHN", "name": "Giao Hang Nhanh", "max_weight_capacity": 5000, "status": "ACTIVE"},
    {"id": 2, "code": "GHTK", "name": "Giao Hang Tiet Kiem", "max_weight_capacity": 3000, "status": "ACTIVE"},
    {"id": 3, "code": "VTP", "name": "Viettel Post", "max_weight_capacity": 10000, "status": "SUSPENDED"},
]

shipments: list[dict] = [
    {
        "id": 1,
        "carrier_id": 1,
        "order_reference": "ORD-2026-001",
        "total_weight": 4200,
        "dispatch_date": "2026-07-01",
        "shift": "MORNING",
    }
]

next_carrier_id = max((c["id"] for c in carriers), default=0) + 1
next_shipment_id = max((s["id"] for s in shipments), default=0) + 1


# ---------- Helpers ----------

def find_carrier(carrier_id: int) -> dict:
    for c in carriers:
        if c["id"] == carrier_id:
            return c
    raise HTTPException(status_code=404, detail="Carrier not found")


# ---------- Carrier endpoints ----------

@app.post("/carriers", response_model=Carrier, status_code=201)
def create_carrier(payload: CarrierCreate):
    global next_carrier_id
    if any(c["code"].lower() == payload.code.lower() for c in carriers):
        raise HTTPException(status_code=400, detail="Carrier code already exists")

    carrier = {"id": next_carrier_id, **payload.model_dump()}
    carriers.append(carrier)
    next_carrier_id += 1
    return carrier


@app.get("/carriers", response_model=list[Carrier])
def list_carriers(
    keyword: Optional[str] = Query(default=None),
    status: Optional[CarrierStatus] = Query(default=None),
    min_weight: Optional[int] = Query(default=None),
):
    result = carriers

    if keyword:
        kw = keyword.lower()
        result = [c for c in result if kw in c["code"].lower() or kw in c["name"].lower()]

    if status:
        result = [c for c in result if c["status"] == status]

    if min_weight is not None:
        result = [c for c in result if c["max_weight_capacity"] >= min_weight]

    return result


@app.get("/carriers/{carrier_id}", response_model=Carrier)
def get_carrier(carrier_id: int):
    return find_carrier(carrier_id)


@app.put("/carriers/{carrier_id}", response_model=Carrier)
def update_carrier(carrier_id: int, payload: CarrierUpdate):
    carrier = find_carrier(carrier_id)

    if any(
        c["code"].lower() == payload.code.lower() and c["id"] != carrier_id
        for c in carriers
    ):
        raise HTTPException(status_code=400, detail="Carrier code already exists")

    carrier.update(payload.model_dump())
    return carrier


@app.delete("/carriers/{carrier_id}", status_code=204)
def delete_carrier(carrier_id: int):
    carrier = find_carrier(carrier_id)
    carriers.remove(carrier)
    return None


# ---------- Shipment endpoints ----------

@app.post("/shipments", response_model=Shipment, status_code=201)
def create_shipment(payload: ShipmentCreate):
    global next_shipment_id
    carrier = find_carrier(payload.carrier_id)

    if carrier["status"] != CarrierStatus.ACTIVE.value:
        raise HTTPException(status_code=400, detail="Carrier is not ACTIVE")

    if payload.total_weight > carrier["max_weight_capacity"]:
        raise HTTPException(
            status_code=400,
            detail="Shipment weight exceeds carrier's max weight capacity",
        )

    if any(
        s["carrier_id"] == payload.carrier_id
        and s["dispatch_date"] == payload.dispatch_date
        and s["shift"] == payload.shift
        for s in shipments
    ):
        raise HTTPException(
            status_code=400,
            detail="Carrier already has a shipment scheduled for this date and shift",
        )

    shipment = {"id": next_shipment_id, **payload.model_dump()}
    shipments.append(shipment)
    next_shipment_id += 1
    return shipment


@app.get("/shipments", response_model=list[Shipment])
def list_shipments():
    return shipments
