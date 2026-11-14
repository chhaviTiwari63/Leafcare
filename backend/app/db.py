import json
from datetime import datetime, timezone

from sqlalchemy import (Column, DateTime, Float, ForeignKey, Integer, String, Text, create_engine)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from .settings import DATABASE_URL

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False)
Base = declarative_base()


def now():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    name = Column(String(120), nullable=False)
    email = Column(String(200), unique=True, index=True, nullable=False)
    password_hash = Column(String(300), nullable=False)
    role = Column(String(20), default="farmer")          # farmer | expert | admin
    language = Column(String(5), default="en")
    created_at = Column(DateTime(timezone=True), default=now)


class Diagnosis(Base):
    __tablename__ = "diagnoses"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    image_file = Column(String(200))
    heatmap_file = Column(String(200), nullable=True)
    status = Column(String(20), index=True)              # asking | answered | abstained | expert_answered
    road = Column(String(10))                            # sure | unsure | unknown
    disease = Column(String(120), nullable=True)
    confidence = Column(Float, nullable=True)
    state_json = Column(Text)                            # full pipeline state (probabilities, questions, advice...)
    expert_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    expert_disease = Column(String(120), nullable=True)  # expert label -> future training data
    expert_reply = Column(Text, nullable=True)
    feedback = Column(String(20), nullable=True)         # helpful | not_helpful
    created_at = Column(DateTime(timezone=True), default=now, index=True)
    updated_at = Column(DateTime(timezone=True), default=now, onupdate=now)

    user = relationship("User", foreign_keys=[user_id])

    @property
    def state(self):
        return json.loads(self.state_json or "{}")

    @state.setter
    def state(self, value):
        self.state_json = json.dumps(value)


def init_db():
    Base.metadata.create_all(engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
