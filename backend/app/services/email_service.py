"""Send password reset email via SMTP (Gmail).

If SMTP not configured, falls back to dev mode: log code + return for client to display.
"""
import smtplib
from email.message import EmailMessage
from typing import Tuple

from loguru import logger

from app.core.config import settings


def send_reset_email(to_email: str, code: str) -> Tuple[bool, str]:
    """Send a 6-digit reset code via email.

    Returns (sent_successfully, mode):
      - (True, 'smtp') if email actually sent
      - (False, 'dev') if no SMTP configured (dev fallback - code in logs only)
      - (False, 'error') if SMTP attempted but failed
    """
    if not settings.SMTP_HOST or not settings.SMTP_USER or not settings.SMTP_PASSWORD:
        logger.warning(
            f"📧 [DEV MODE] Password reset code for {to_email}: {code} "
            f"(SMTP not configured — set SMTP_HOST/SMTP_USER/SMTP_PASSWORD in .env)"
        )
        return False, "dev"

    msg = EmailMessage()
    msg["Subject"] = "[HUPH Nutrition] Mã đặt lại mật khẩu"
    msg["From"] = settings.EMAIL_FROM or settings.SMTP_USER
    msg["To"] = to_email
    msg.set_content(
        f"Xin chào,\n\n"
        f"Mã đặt lại mật khẩu của bạn là: {code}\n\n"
        f"Mã có hiệu lực trong 15 phút. Nếu bạn không yêu cầu, vui lòng bỏ qua.\n\n"
        f"— HUPH Nutrition Platform\n"
        f"Trường Đại học Y tế Công cộng"
    )
    msg.add_alternative(
        f"""
        <html><body style="font-family: -apple-system, sans-serif; max-width: 540px; margin: auto;">
          <div style="background: #214E37; color: white; padding: 24px; border-radius: 8px 8px 0 0;">
            <h2 style="margin: 0;">🍃 HUPH Nutrition Platform</h2>
            <p style="margin: 4px 0 0; opacity: .8; font-size: 14px;">Trường Đại học Y tế Công cộng</p>
          </div>
          <div style="background: #f5f5f5; padding: 24px; border-radius: 0 0 8px 8px;">
            <p>Xin chào,</p>
            <p>Bạn đã yêu cầu đặt lại mật khẩu. Mã xác nhận của bạn:</p>
            <div style="background: white; padding: 16px; text-align: center; border-radius: 6px; margin: 16px 0; border: 2px dashed #80CD27;">
              <div style="font-size: 32px; font-weight: bold; letter-spacing: 8px; color: #214E37;">{code}</div>
            </div>
            <p style="font-size: 13px; color: #666;">Mã có hiệu lực trong 15 phút. Nếu bạn không yêu cầu, hãy bỏ qua email này.</p>
          </div>
        </body></html>
        """,
        subtype="html",
    )

    try:
        with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT or 465) as smtp:
            smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            smtp.send_message(msg)
        logger.info(f"✓ Reset email sent to {to_email}")
        return True, "smtp"
    except Exception as e:
        logger.error(f"❌ SMTP send failed for {to_email}: {e}")
        # Fallback log so admin can at least retrieve code
        logger.warning(f"📧 [SMTP FAILED FALLBACK] Code for {to_email}: {code}")
        return False, "error"
