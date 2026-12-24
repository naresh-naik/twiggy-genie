import os
import uuid

from sqlalchemy import ARRAY, JSON, CheckConstraint, ForeignKey, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

url = os.getenv("DATABASE_URL", "sqlite:///twiggy.db")
if url.startswith(("postgresql://", "postgres://")):
    url = "postgresql+psycopg://" + url.split("://", 1)[1]
engine = create_engine(url, pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(primary_key=True, default=lambda: uuid.uuid4().hex)
    email: Mapped[str | None] = mapped_column(String(254), unique=True)
    password: Mapped[str | None]
    profile: Mapped[dict] = mapped_column(JSON)
    revision: Mapped[int] = mapped_column(default=1)
    state: Mapped[dict] = mapped_column(JSON, default=dict)


class Token(Base):
    __tablename__ = "tokens"
    digest: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires: Mapped[float]


class Catalogue:
    """Read a row as the plain dictionary that policy checks, quotes and order snapshots use."""

    def as_dict(self):
        return {c.key: getattr(self, c.key) for c in self.__table__.columns}


class Restaurant(Catalogue, Base):
    __tablename__ = "restaurants"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 0 AND 5", name="restaurants_rating"),
        CheckConstraint("price_band BETWEEN 1 AND 4", name="restaurants_price_band"),
    )
    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    city: Mapped[str] = mapped_column(index=True)
    cuisine: Mapped[str]
    # Untrusted text from the dataset. No tool returns it.
    description: Mapped[str]
    lat: Mapped[float]
    lng: Mapped[float]
    rating: Mapped[float]
    open_hours: Mapped[str]
    is_open: Mapped[bool]
    price_band: Mapped[int]


class Dish(Catalogue, Base):
    __tablename__ = "dishes"
    __table_args__ = (
        CheckConstraint("veg_type IN ('veg', 'egg', 'nonveg')", name="dishes_veg_type"),
        CheckConstraint("spice_level BETWEEN 0 AND 5", name="dishes_spice_level"),
        CheckConstraint("price > 0", name="dishes_price"),
        CheckConstraint("prep_minutes >= 0", name="dishes_prep_minutes"),
        CheckConstraint("rating BETWEEN 0 AND 5", name="dishes_rating"),
    )
    id: Mapped[str] = mapped_column(primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    name: Mapped[str]
    veg_type: Mapped[str]
    jain_friendly: Mapped[bool]
    spice_level: Mapped[int]
    allergens: Mapped[list] = mapped_column(ARRAY(String).with_variant(JSON(), "sqlite"))
    price: Mapped[int]
    prep_minutes: Mapped[int]
    rating: Mapped[float]
