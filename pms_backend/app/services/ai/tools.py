from langchain.tools import tool
from pydantic import BaseModel, Field
from datetime import date, datetime
from typing import Optional
from sqlalchemy.orm import Session

# Import your service and models
from app.services.booking_service import BookingService
from app.schemas.booking import BookingCreateRequest, GuestCreate
from app.db.session import SessionLocal  # Your DB session factory
from app.db.models import RoomType
from app.services.ai.booking_tool import book_room_tool
from sqlalchemy import select

# --- 1. Define the Input Schema for the AI ---
class BookRoomInput(BaseModel):
    """
    Schema for the book_room tool.
    The AI will try to fill these fields based on the user's chat.
    """
    room_type_name: str = Field(
        ..., 
        description="The exact name of the room type (e.g., 'Deluxe King', 'Ocean Suite')."
    )
    check_in: str = Field(
        ..., 
        description="Check-in date in YYYY-MM-DD format (e.g., '2024-05-20')."
    )
    check_out: str = Field(
        ..., 
        description="Check-out date in YYYY-MM-DD format."
    )
    guest_email: str = Field(..., description="The guest's email address.")
    guest_name: str = Field(..., description="The guest's full name.")
    guest_phone: Optional[str] = Field(None, description="The guest's phone number.")

# --- 2. Define the Tool Function ---
@tool(args_schema=BookRoomInput)
def book_room_tool(
    room_type_name: str, 
    check_in: str, 
    check_out: str, 
    guest_email: str, 
    guest_name: str,
    guest_phone: str = "N/A"
) -> str:
    """
    Use this tool to create a hotel reservation.
    Returns the confirmation code if successful, or an error message if sold out.
    """
    db: Session = SessionLocal()  # Open a fresh DB session
    try:
        # A. Resolve Room Name to ID (AI thinks in names, DB needs IDs)
        stmt = select(RoomType).where(RoomType.name == room_type_name)
        room_type = db.scalar(stmt)
        
        if not room_type:
            return f"Error: I couldn't find a room type called '{room_type_name}'. Available types are: Deluxe King, Standard Queen."

        # B. Parse Dates (AI sends strings, Service needs Date objects)
        try:
            d_in = datetime.strptime(check_in, "%Y-%m-%d").date()
            d_out = datetime.strptime(check_out, "%Y-%m-%d").date()
        except ValueError:
            return "Error: Dates must be in YYYY-MM-DD format."

        # C. Prepare the Request Object
        # Split name for simplicity
        first_name, *last_name_parts = guest_name.split(" ", 1)
        last_name = last_name_parts[0] if last_name_parts else ""

        guest_data = GuestCreate(
            first_name=first_name,
            last_name=last_name,
            email=guest_email,
            phone=guest_phone
        )

        booking_req = BookingCreateRequest(
            room_type_id=room_type.id,
            check_in_date=d_in,
            check_out_date=d_out,
            guest=guest_data,
            source="AI_Agent"
        )

        # D. Call the Service Layer
        service = BookingService(db)
        booking = service.create_booking(booking_req)

        return f"Booking confirmed successfully! The confirmation code is {booking.confirmation_code}. The total price is ${booking.total_amount}."

    except Exception as e:
        # Catch business logic errors (Sold Out, etc.) and return as text
        # effectively telling the AI "Booking failed because..."
        return f"Booking failed: {str(e)}"
    
    finally:
        db.close() # Always close the session!

def get_agent_tools():
    # 1. Knowledge Base Tool (RAG)
    policy_tool = get_hotel_policy_tool()
    
    # 2. Transactional Tools (SQL)
    # (Assuming book_room_tool is already decorated with @tool as shown in previous step)
    
    return [policy_tool, book_room_tool]