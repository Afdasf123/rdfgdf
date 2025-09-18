import asyncio
import imaplib
import email
import re
import ssl
from email.header import decode_header
from .logger import get_logger

log = get_logger(__name__)

class PaymentOracle:
    def __init__(self, config: dict):
        self.imap_config = config['imap']
        self.payment_regex = {k: re.compile(v) for k, v in self.imap_config['payment_regex'].items()}

    async def _connect(self):
        loop = asyncio.get_running_loop()
        context = ssl.create_default_context()
        mail = await loop.run_in_executor(
            None, lambda: imaplib.IMAP4_SSL(
                self.imap_config['server'], self.imap_config['port'], ssl_context=context
            )
        )
        await loop.run_in_executor(None, mail.login, self.imap_config['username'], self.imap_config['password'])
        return mail

    def _parse_body(self, msg):
        if msg.is_multipart():
            for part in msg.walk():
                if part.get_content_type() == 'text/plain' and 'attachment' not in str(part.get('Content-Disposition')):
                    try:
                        return part.get_payload(decode=True).decode('utf-8')
                    except UnicodeDecodeError:
                        return part.get_payload(decode=True).decode('latin-1', errors='ignore')
        else:
            try:
                return msg.get_payload(decode=True).decode('utf-8')
            except UnicodeDecodeError:
                return msg.get_payload(decode=True).decode('latin-1', errors='ignore')
        return ""

    async def check_for_new_payments(self) -> list:
        log.info("Checking for new payments via IMAP...")
        confirmed_payments = []
        mail = None
        try:
            mail = await self._connect()
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, mail.select, 'inbox')
            _, data = await loop.run_in_executor(None, mail.search, None, 'UNSEEN')
            
            for e_id in data[0].split():
                _, msg_data = await loop.run_in_executor(None, mail.fetch, e_id, '(RFC822)')
                msg = email.message_from_bytes(msg_data[0][1])
                sender = decode_header(msg['From'])[0][0]
                sender = sender.decode() if isinstance(sender, bytes) else sender

                if not any(whitelisted in sender for whitelisted in self.imap_config['sender_whitelist']):
                    await loop.run_in_executor(None, mail.store, e_id, '+FLAGS', '\\Seen')
                    continue

                body = self._parse_body(msg)
                if not body:
                    await loop.run_in_executor(None, mail.store, e_id, '+FLAGS', '\\Seen')
                    continue

                amount_match = self.payment_regex['amount'].search(body)
                ref_match = self.payment_regex['reference'].search(body)

                if amount_match and ref_match:
                    payment = {'amount': float(amount_match.group(1)), 'reference': ref_match.group(1).strip()}
                    confirmed_payments.append(payment)
                    log.info(f"Confirmed payment parsed: {payment}")
                else:
                    log.warning(f"Could not parse payment details from email from {sender}.")
                
                await loop.run_in_executor(None, mail.store, e_id, '+FLAGS', '\\Seen')
        except Exception:
            log.exception("An error occurred during payment check.")
        finally:
            if mail:
                await asyncio.get_running_loop().run_in_executor(None, mail.logout)
                log.info("Logged out from IMAP server.")
        
        return confirmed_payments
