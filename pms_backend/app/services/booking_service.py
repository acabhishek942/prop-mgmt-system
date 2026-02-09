from sqlalchemy.orm import Session
from sqlalchemy import select, and_, func
from datetime import date, timedelta
from fastapi import HTTPException, status
from typing import List, Optional

# Import your models and schemas
from app.db.models import (
    Booking, BookingRoom, DailyInventory, Guest, 
    RoomType, BookingStatus
)
# Assuming you have a Pydantic schema for input validation
from app.schemas.booking import BookingCreateRequest

class BookingService:
    def __init__(self, db: Session):
        self.db = db

    def check_availability(self, room_type_id: int, check_in: date, check_out: date) -> bool:
        """
        Lightweight check for the UI or AI to answer 'Is it available?'
        Does NOT lock the database.
        """
        # 1. Calculate number of nights
        num_nights = (check_out - check_in).days
        if num_nights < 1:
            raise HTTPException(status_code=400, detail="Check-out must be after check-in")

        # 2. Query inventory for the date range
        stmt = select(DailyInventory).where(
            and_(
                DailyInventory.room_type_id == room_type_id,
                DailyInventory.date >= check_in,
                DailyInventory.date < check_out  # We don't need inventory for the checkout day itself
            )
        )
        inventory_records = self.db.scalars(stmt).all()

        # 3. Validation
        if len(inventory_records) != num_nights:
            # Missing inventory records implies the hotel isn't set up for these dates
            return False

        # 4. Check if any single day is sold out or closed
        for record in inventory_records:
            if record.is_closed or (record.booked_count >= record.total_inventory):
                return False

        return True

    def create_booking(self, booking_request: BookingCreateRequest) -> Booking:
        """
        Transactional booking creation.
        Uses 'SELECT FOR UPDATE' to lock inventory rows.
        """
        try:
            # Start a transaction block (handled by Session usually, but logic matters here)
            
            # 1. Get or Create Guest
            guest = self._get_or_create_guest(booking_request.guest)
            
            check_in = booking_request.check_in_date
            check_out = booking_request.check_out_date
            room_type_id = booking_request.room_type_id
            
            # 2. LOCKING QUERY: Select inventory rows and lock them
            # This prevents other transactions from modifying these specific rows
            # until this transaction commits or rolls back.
            stmt = select(DailyInventory).where(
                and_(
                    DailyInventory.room_type_id == room_type_id,
                    DailyInventory.date >= check_in,
                    DailyInventory.date < check_out
                )
            ).with_for_update()  # <--- CRITICAL: This is the row-level lock
            
            inventory_records = self.db.scalars(stmt).all()
            
            # 3. Strict Validation inside the lock
            num_nights = (check_out - check_in).days
            if len(inventory_records) != num_nights:
                raise HTTPException(status_code=400, detail="Inventory not defined for these dates.")
                
            total_price = 0.0
            
            for record in inventory_records:
                if record.is_closed:
                    raise HTTPException(status_code=409, detail=f"Room is closed on {record.date}")
                if record.booked_count >= record.total_inventory:
                    raise HTTPException(status_code=409, detail=f"Room sold out on {record.date}")
                
                # Increment the booked count
                record.booked_count += 1
                
                # Calculate price (simple sum, can be complex logic later)
                total_price += float(record.base_price)

            # 4. Create the Booking Record
            new_booking = Booking(
                confirmation_code=self._generate_conf_code(),
                guest_id=guest.id,
                status=BookingStatus.CONFIRMED,
                total_amount=total_price,
                source=booking_request.source # "AI" or "Website"
            )
            self.db.add(new_booking)
            self.db.flush() # Flush to get the new_booking.id

            # 5. Create the BookingRoom Line Item
            booking_room = BookingRoom(
                booking_id=new_booking.id,
                room_type_id=room_type_id,
                check_in_date=check_in,
                check_out_date=check_out,
                price_per_night=total_price / num_nights # Simplified avg price
            )
            self.db.add(booking_room)

            # 6. Commit the transaction
            self.db.commit()
            
            # 7. Refresh to return full data
            self.db.refresh(new_booking)
            return new_booking

        except Exception as e:
            self.db.rollback() # Undo changes if anything failed
            raise e

    def _get_or_create_guest(self, guest_data) -> Guest:
        """Helper to find existing guest by email or create new"""
        stmt = select(Guest).where(Guest.email == guest_data.email)
        guest = self.db.scalar(stmt)
        
        if not guest:
            guest = Guest(
                first_name=guest_data.first_name,
                last_name=guest_data.last_name,
                email=guest_data.email,
                phone=guest_data.phone,
                preferences=guest_data.preferences
            )
            self.db.add(guest)
            self.db.flush()
        return guest

    def _generate_conf_code(self) -> str:
        """Generates a random logical confirmation code like 'BK-8X29'"""
        import random, string
        suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        return f"BK-{suffix}"