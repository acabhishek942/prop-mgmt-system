from fastapi_mail import FastMail, MessageSchema, ConnectionConfig, MessageType
from pydantic import EmailStr
from app.core.config import settings # Assuming you have env vars loaded here

# 1. Configuration (Load from .env)
conf = ConnectionConfig(
    MAIL_USERNAME=settings.MAIL_USERNAME,
    MAIL_PASSWORD=settings.MAIL_PASSWORD,
    MAIL_FROM=settings.MAIL_FROM,
    MAIL_PORT=587,
    MAIL_SERVER=settings.MAIL_SERVER, # e.g., "smtp.gmail.com"
    MAIL_STARTTLS=True,
    MAIL_SSL_TLS=False,
    USE_CREDENTIALS=True,
    VALIDATE_CERTS=True
)

# 2. The Async Send Function
async def send_booking_confirmation_email(
    email_to: EmailStr, 
    guest_name: str, 
    confirmation_code: str, 
    amount: float
):
    """
    Constructs and sends the email.
    """
    
    html = f"""
    <h3>Booking Confirmed!</h3>
    <p>Dear {guest_name},</p>
    <p>Thank you for choosing OceanView Resort.</p>
    <p><strong>Confirmation Code:</strong> {confirmation_code}</p>
    <p><strong>Total Price:</strong> ${amount}</p>
    <p>We look forward to hosting you!</p>
    """

    message = MessageSchema(
        subject="Booking Confirmation - OceanView Resort",
        recipients=[email_to],
        body=html,
        subtype=MessageType.html
    )

    fm = FastMail(conf)
    await fm.send_message(message)