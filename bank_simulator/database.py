"""Database tables and connection."""

from sqlalchemy import String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from bank_simulator.config import DATABASE_URL

# hide_parameters keeps names and saved values out of error messages and logs
engine = create_engine(DATABASE_URL, hide_parameters=True)
Session = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


class AccountRecord(Base):
    __tablename__ = "accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner: Mapped[str] = mapped_column(String, unique=True)
    encrypted_balance: Mapped[str] = mapped_column(Text)
    base_currency: Mapped[str] = mapped_column(String)
    hashed_pin: Mapped[str] = mapped_column(Text)


class TransactionLog(Base):
    __tablename__ = "logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    encrypted_message: Mapped[str] = mapped_column(Text)


def create_tables() -> None:
    Base.metadata.create_all(engine)
