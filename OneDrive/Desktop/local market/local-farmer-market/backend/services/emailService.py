"""SMTP email service for notifications and password resets."""

import os
import smtplib
from email.message import EmailMessage
from typing import Tuple


class EmailService:
    """Handles outgoing SMTP emails."""

    @staticmethod
    def is_configured() -> bool:
        host = os.environ.get("SMTP_HOST", "").strip()
        user = os.environ.get("SMTP_USERNAME", "").strip()
        pw = os.environ.get("SMTP_PASSWORD", "").strip()
        if not host or not user or not pw:
            return False
        if "your-email" in user or "your-app-password" in pw:
            return False
        return True

    @staticmethod
    def send_email(to_email: str, subject: str, html_body: str, text_body: str = "") -> Tuple[bool, str]:
        """Send an email via SMTP. Returns (sent_ok, message)."""
        if not EmailService.is_configured():
            return False, "SMTP credentials are not configured in .env."

        host = os.environ.get("SMTP_HOST", "smtp.gmail.com").strip()
        port = int(os.environ.get("SMTP_PORT", "587"))
        use_tls = os.environ.get("SMTP_USE_TLS", "True").lower() in ("true", "1", "yes")
        username = os.environ.get("SMTP_USERNAME", "").strip()
        password = os.environ.get("SMTP_PASSWORD", "").strip()
        from_email = os.environ.get("SMTP_FROM_EMAIL", username).strip() or username
        from_name = os.environ.get("SMTP_FROM_NAME", "Local Farmer Market").strip()

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = f"{from_name} <{from_email}>"
        msg["To"] = to_email
        msg.set_content(text_body or "Please view this message in an HTML-capable email client.")
        msg.add_alternative(html_body, subtype="html")

        try:
            if port == 465 and not use_tls:
                with smtplib.SMTP_SSL(host, port, timeout=15) as server:
                    server.login(username, password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(host, port, timeout=15) as server:
                    server.ehlo()
                    if use_tls:
                        server.starttls()
                        server.ehlo()
                    server.login(username, password)
                    server.send_message(msg)
            return True, "Email sent successfully."
        except Exception as exc:
            return False, f"Failed to send email: {exc}"

    @staticmethod
    def send_password_reset_email(to_email: str, full_name: str, reset_link: str, token: str, expiry_minutes: int) -> Tuple[bool, str]:
        """Send a password reset email containing a secure verification link."""
        subject = "Reset Your Password - Local Farmer Market"
        text_body = (
            f"Hello {full_name},\n\n"
            f"We received a request to reset your Local Farmer Market password.\n"
            f"Open this link to verify your token and set a new password (valid for {expiry_minutes} minutes):\n"
            f"{reset_link}\n\n"
            f"Or enter this reset token on the Verify Reset Token page:\n{token}\n\n"
            f"If you did not request this, you can safely ignore this email.\n"
        )
        html_body = f"""
        <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; border: 1px solid #d9ead3; border-radius: 10px; overflow: hidden;">
            <div style="background: #2e7d32; color: #ffffff; padding: 20px 24px;">
                <h2 style="margin: 0;">Local Farmer Market</h2>
                <p style="margin: 4px 0 0; opacity: 0.9;">Password Reset Request</p>
            </div>
            <div style="padding: 24px; color: #263238; line-height: 1.6;">
                <p>Hello <strong>{full_name}</strong>,</p>
                <p>We received a request to reset the password for your account. Click the button below to verify your reset token and create a new password:</p>
                <p style="text-align: center; margin: 28px 0;">
                    <a href="{reset_link}" style="background: #2e7d32; color: #ffffff; text-decoration: none; padding: 12px 26px; border-radius: 6px; font-weight: bold; display: inline-block;">
                        Reset My Password
                    </a>
                </p>
                <p>This link will expire in <strong>{expiry_minutes} minutes</strong> and can only be used once.</p>
                <p style="font-size: 13px; color: #546e7a;">If the button doesn't work, copy and paste this URL into your browser:<br><a href="{reset_link}">{reset_link}</a></p>
                <hr style="border: none; border-top: 1px solid #eceff1; margin: 20px 0;">
                <p style="font-size: 12px; color: #78909c;">If you did not request a password reset, please ignore this email.</p>
            </div>
        </div>
        """
        return EmailService.send_email(to_email, subject, html_body, text_body)
