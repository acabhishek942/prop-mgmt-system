from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, ForeignKey, 
    Numeric, Text, Enum as SQLEnum, JSON, Date
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from datetime import datetime
import enum

# 1. Base Setup
class Base(DeclarativeBase):
    pass

# 2. Timestamp Mixin (DRY Principle)
class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), onupdate=func.now(), nullable=True)

# --- ENUMS (Strict constraints for the AI) ---
class RoomStatus(enum.Enum):
    AVAILABLE = "Available"
    OCCUPIED = "Occupied"
    MAINTENANCE = "Maintenance"
    OUT_OF_ORDER = "Out_of_Order"

class BookingStatus(enum.Enum):
    PENDING = "Pending"
    CONFIRMED = "Confirmed"
    CHECKED_IN = "CheckedIn"
    CHECKED_OUT = "CheckedOut"
    CANCELLED = "Cancelled"

class TaskPriority(enum.Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class Property(Base, TimestampMixin):
    __tablename__ = 'properties'
    
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    address: Mapped[str] = mapped_column(Text)
    settings: Mapped[dict] = mapped_column(JSON, default={}) # Store currency, timezone, etc.

    room_types = relationship("RoomType", back_populates="property")

class RoomType(Base, TimestampMixin):
    __tablename__ = 'room_types'
    
    id: Mapped[int] = mapped_column(primary_key=True)
    property_id: Mapped[int] = mapped_column(ForeignKey('properties.id'))
    
    name: Mapped[str] = mapped_column(String(50))  # e.g., "Deluxe King"
    description: Mapped[str] = mapped_column(Text) # AI reads this to answer guest questions
    base_occupancy: Mapped[int] = mapped_column(Integer)
    max_occupancy: Mapped[int] = mapped_column(Integer)
    amenities: Mapped[dict] = mapped_column(JSON) # e.g., {"wifi": true, "view": "ocean"}
    
    # Relationships
    property = relationship("Property", back_populates="room_types")
    rooms = relationship("Room", back_populates="room_type")
    rate_plans = relationship("RatePlan", back_populates="room_type")

class Room(Base, TimestampMixin):
    __tablename__ = 'rooms'
    
    id: Mapped[int] = mapped_column(primary_key=True)
    room_type_id: Mapped[int] = mapped_column(ForeignKey('room_types.id'))
    
    room_number: Mapped[str] = mapped_column(String(10), unique=True)
    floor_number: Mapped[int] = mapped_column(Integer)
    status: Mapped[RoomStatus] = mapped_column(SQLEnum(RoomStatus), default=RoomStatus.AVAILABLE)
    is_clean: Mapped[bool] = mapped_column(Boolean, default=True)
    
    room_type = relationship("RoomType", back_populates="rooms")


class RatePlan(Base):
    __tablename__ = 'rate_plans'
    
    id: Mapped[int] = mapped_column(primary_key=True)
    room_type_id: Mapped[int] = mapped_column(ForeignKey('room_types.id'))
    
    name: Mapped[str] = mapped_column(String(50)) # e.g., "Non-Refundable"
    cancellation_policy: Mapped[str] = mapped_column(Text)
    
    room_type = relationship("RoomType", back_populates="rate_plans")

class DailyInventory(Base):
    __tablename__ = 'daily_inventory'
    
    # Composite PK: (date + room_type) uniquely identifies a record
    date: Mapped[Date] = mapped_column(Date, primary_key=True)
    room_type_id: Mapped[int] = mapped_column(ForeignKey('room_types.id'), primary_key=True)
    
    total_inventory: Mapped[int] = mapped_column(Integer) # Total rooms built
    booked_count: Mapped[int] = mapped_column(Integer, default=0)
    base_price: Mapped[float] = mapped_column(Numeric(10, 2))
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False)


class Guest(Base, TimestampMixin):
    __tablename__ = 'guests'
    
    id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str] = mapped_column(String(50))
    last_name: Mapped[str] = mapped_column(String(50))
    email: Mapped[str] = mapped_column(String(100), unique=True)
    phone: Mapped[str] = mapped_column(String(20))
    preferences: Mapped[str] = mapped_column(Text, nullable=True) # AI Notes: "Allergic to nuts"

    bookings = relationship("Booking", back_populates="guest")

class Booking(Base, TimestampMixin):
    __tablename__ = 'bookings'
    
    id: Mapped[int] = mapped_column(primary_key=True)
    confirmation_code: Mapped[str] = mapped_column(String(12), unique=True, index=True)
    guest_id: Mapped[int] = mapped_column(ForeignKey('guests.id'))
    
    status: Mapped[BookingStatus] = mapped_column(SQLEnum(BookingStatus), default=BookingStatus.PENDING)
    total_amount: Mapped[float] = mapped_column(Numeric(10, 2))
    source: Mapped[str] = mapped_column(String(20)) # "AI_Agent", "Walk_In", "OTA"
    
    guest = relationship("Guest", back_populates="bookings")
    booking_rooms = relationship("BookingRoom", back_populates="booking")

class BookingRoom(Base):
    __tablename__ = 'booking_rooms'
    
    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey('bookings.id'))
    room_type_id: Mapped[int] = mapped_column(ForeignKey('room_types.id'))
    assigned_room_id: Mapped[int] = mapped_column(ForeignKey('rooms.id'), nullable=True)
    
    check_in_date: Mapped[Date] = mapped_column(Date)
    check_out_date: Mapped[Date] = mapped_column(Date)
    price_per_night: Mapped[float] = mapped_column(Numeric(10, 2))
    
    booking = relationship("Booking", back_populates="booking_rooms")


class StaffTask(Base, TimestampMixin):
    __tablename__ = 'staff_tasks'
    
    id: Mapped[int] = mapped_column(primary_key=True)
    description: Mapped[str] = mapped_column(Text)
    priority: Mapped[TaskPriority] = mapped_column(SQLEnum(TaskPriority), default=TaskPriority.MEDIUM)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    
    assigned_to_id: Mapped[int] = mapped_column(ForeignKey('staff.id'), nullable=True) # Assuming a Staff table exists
    related_room_id: Mapped[int] = mapped_column(ForeignKey('rooms.id'), nullable=True)

class AIConversationLog(Base, TimestampMixin):
    __tablename__ = 'ai_logs'
    
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    guest_id: Mapped[int] = mapped_column(ForeignKey('guests.id'), nullable=True)
    
    message_content: Mapped[str] = mapped_column(Text)
    sender: Mapped[str] = mapped_column(String(10)) # "User" or "AI"
    intent_detected: Mapped[str] = mapped_column(String(50), nullable=True)
    tool_calls: Mapped[dict] = mapped_column(JSON, nullable=True) # Store exact API args used