from sqlalchemy import (
    Column, Integer, String, Text, Numeric, DateTime
)
from sqlalchemy.sql import func
from app.db.base import Base


class Tender(Base):
    __tablename__ = "tenders"

    id = Column(Integer, primary_key=True)
    annonce_id = Column(String(64), unique=True, nullable=False, index=True)
    objet = Column(Text, nullable=False)
    organisme = Column(String(512), nullable=False)
    type_organisme = Column(String(64))
    type_marche = Column(String(64))
    procedure = Column(String(64))
    region = Column(String(128), index=True)
    wilaya = Column(String(128))
    date_publication = Column(DateTime(timezone=True), index=True)
    date_ouverture = Column(DateTime(timezone=True), index=True)
    montant_estime = Column(Numeric(15, 2))
    cautionnement = Column(Numeric(15, 2))
    numero_ao = Column(String(128))
    prix_dossier = Column(Numeric(10, 2), default=0)
    statut = Column(String(32), default="active", index=True)
    source = Column(String(64), default="marchespublics")
    contact_acheteur = Column(Text)
    dossier_url = Column(Text)
    pv_url = Column(Text)
    resultat = Column(Text)
    mots_cles = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
