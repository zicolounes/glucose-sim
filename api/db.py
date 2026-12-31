import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from datetime import datetime
from sqlalchemy import DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


load_dotenv()
engine = create_engine(os.environ.get("DATABASE_URL", "sqlite:///./test.db"), pool_pre_ping=True)


class Base(DeclarativeBase):
    pass

class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    carbs_g: Mapped[float]
    protein_g: Mapped[float]
    fat_g: Mapped[float]
    trend_30: Mapped[float]
    workout_after: Mapped[bool]
    mins_since_workout: Mapped[float]
    glucose_at_meal: Mapped[float]
    hour: Mapped[int]
    mins_since_last_meal: Mapped[float]
    change_60: Mapped[float]

if __name__ == "__main__":
    Base.metadata.create_all(engine)
    print("tables created")
    