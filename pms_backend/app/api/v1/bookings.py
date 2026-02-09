from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.schemas.booking import BookingCreateRequest, BookingResponse
from app.services.booking_service import BookingService
from app.utils.email import send_booking_confirmation_email # Import the function

router = APIRouter()

@router.post("/", response_model=BookingResponse)
async def create_booking_endpoint(
    booking_request: BookingCreateRequest,
    background_tasks: BackgroundTasks,  # <--- Inject BackgroundTasks
    db: Session = Depends(get_db)
):
    service = BookingService(db)
    
    # 1. Create the booking (Synchronous DB Transaction)
    # This might raise HTTPExceptions (Sold Out, etc.) which stops execution here.
    new_booking = service.create_booking(booking_request)

    # 2. Schedule the Email Task
    # This function is NOT called yet. It is added to a queue.
    background_tasks.add_task(
        send_booking_confirmation_email,
        email_to=new_booking.guest.email,
        guest_name=f"{new_booking.guest.first_name} {new_booking.guest.last_name}",
        confirmation_code=new_booking.confirmation_code,
        amount=new_booking.total_amount
    )

    # 3. Return Response Immediately
    # The user gets this JSON instantly. The email sends 1-2 seconds later.
    return new_booking