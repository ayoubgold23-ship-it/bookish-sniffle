from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel


class TenderBase(BaseModel):
    annonce_id: str
    objet: str
    organisme: str
    type_organisme: str | None = None
    type_marche: str | None = None
    procedure: str | None = None
    region: str | None = None
    wilaya: str | None = None
    date_publication: datetime | None = None
    date_ouverture: datetime | None = None
    montant_estime: Decimal | None = None
    cautionnement: Decimal | None = None
    numero_ao: str | None = None
    prix_dossier: Decimal | None = None
    statut: str = "active"
    source: str = "marchespublics"
    contact_acheteur: str | None = None
    dossier_url: str | None = None
    pv_url: str | None = None
    resultat: str | None = None
    mots_cles: str | None = None


class TenderCreate(TenderBase):
    pass


class TenderRead(TenderBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TenderListItem(BaseModel):
    id: int
    annonce_id: str
    objet: str
    organisme: str
    region: str | None = None
    date_ouverture: datetime | None = None
    montant_estime: Decimal | None = None
    statut: str
    source: str

    model_config = {"from_attributes": True}


class PaginatedTenders(BaseModel):
    items: list[TenderListItem]
    total: int
    page: int
    size: int
    pages: int
