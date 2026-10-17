"""Send a Markdown report by Gmail SMTP (SMTP_USERNAME / SMTP_PASSWORD / MAIL_TO)."""

import logging
import os
import smtplib
from email.message import EmailMessage

import markdown

log = logging.getLogger(__name__)

_STYLE = """
body { font-family: -apple-system, 'Segoe UI', 'Noto Sans TC', sans-serif; color: #1f2328; max-width: 960px; }
table { border-collapse: collapse; font-size: 13px; margin: 8px 0; }
th, td { border: 1px solid #d0d7de; padding: 4px 8px; }
th { background: #f6f8fa; }
blockquote { color: #59636e; border-left: 3px solid #d0d7de; margin: 0; padding-left: 12px; }
"""


def send_markdown(subject: str, md: str, footer_url: str | None = None) -> bool:
    user, password = os.getenv("SMTP_USERNAME"), os.getenv("SMTP_PASSWORD")
    to = os.getenv("MAIL_TO")
    if not (user and password and to):
        log.warning("SMTP_USERNAME / SMTP_PASSWORD / MAIL_TO not set; email skipped")
        return False
    if footer_url:
        md += f"\n\n[在 GitHub 查看完整報告]({footer_url})\n"
    html = markdown.markdown(md, extensions=["tables"])

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"Rags2Riches <{user}>"
    msg["To"] = to
    msg.set_content(md)
    msg.add_alternative(f"<html><head><style>{_STYLE}</style></head><body>{html}</body></html>",
                        subtype="html")
    with smtplib.SMTP_SSL(os.getenv("SMTP_HOST", "smtp.gmail.com"), 465, timeout=60) as s:
        s.login(user, password)
        s.send_message(msg)
    log.info("email sent to %s", to)
    return True
