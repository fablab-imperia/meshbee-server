"""Outgoing email over SMTP.

Provider-neutral on purpose: any server that speaks SMTP works (Resend, Brevo,
SES, a fablab's own server, an unauthenticated local relay, Mailpit in
development). Standard library only, no framework, no database.

The caller decides whether email is configured at all and builds the
`SmtpConfig`; this module only sends. A failure of any kind reaches the caller
as `errors.Unavailable`, never as an `smtplib` or socket exception. The log names
the server and the recipient; the password and the message body (which may hold
a reset link) appear nowhere.
"""

import logging
import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parseaddr
from functools import cache
from importlib.resources import files
from typing import Literal

from meshbee_core.errors import Unavailable

logger = logging.getLogger(__name__)

SmtpSecurity = Literal["ssl", "starttls", "none"]

# The usual port for each kind of connection, when none is configured.
DEFAULT_PORTS: dict[str, int] = {"ssl": 465, "starttls": 587, "none": 25}


def tls_context() -> ssl.SSLContext:
    """
    A TLS context that verifies the server: a trusted certificate, for this host name.

    `create_default_context()` already does both; they are set again so that
    nobody loosens them by accident, and so a reader need not know the default.
    """
    context = ssl.create_default_context()
    context.check_hostname = True
    context.verify_mode = ssl.CERT_REQUIRED
    return context


def is_single_address(value: str) -> bool:
    """Whether `value` is exactly one plain address: no list, no display name, no line break."""
    if any(c in value for c in ',;<>"\r\n') or any(c.isspace() for c in value):
        return False
    local, at, domain = value.partition("@")
    return bool(at and local and "." in domain and "@" not in domain)


# Names that never receive mail on the internet: reserved for documentation and
# testing (RFC 2606, 6761), multicast DNS (6762), Tor (7686), home networks
# (RFC 8375, ICANN's .internal) and the common, unofficial .lan. A domain matches
# when it is one of these or a subdomain of one.
RESERVED_DOMAINS = frozenset(
    {
        "local",
        "localhost",
        "test",
        "example",
        "invalid",
        "internal",
        "lan",
        "onion",
        "home.arpa",
        "example.com",
        "example.net",
        "example.org",
    }
)

# IANA's list of top-level domains, copied as is: refresh it with
# curl -o meshbee_core/data/tlds-alpha-by-domain.txt https://data.iana.org/TLD/tlds-alpha-by-domain.txt
TLD_FILE = "tlds-alpha-by-domain.txt"


@cache
def known_tlds() -> frozenset[str]:
    """Every top-level domain in IANA's root zone, lowercased (IDNs in punycode)."""
    text = (files("meshbee_core") / "data" / TLD_FILE).read_text(encoding="ascii")
    return frozenset(
        line.strip().lower()
        for line in text.splitlines()
        if line.strip() and not line.startswith("#")
    )


def is_deliverable_domain(address: str) -> bool:
    """
    Whether the domain of `address` could receive mail at all, judged offline.

    Refuses reserved names (`beehive.local`, `example.com`) and top-level domains
    that do not exist (`torre.paponi`). It does not look anything up, so a typo
    under a real TLD (`gmial.com`) still passes.
    """
    domain = address.rpartition("@")[2].lower().removesuffix(".")
    labels = domain.split(".")
    if len(labels) < 2 or not all(labels):
        return False
    if any(".".join(labels[i:]) in RESERVED_DOMAINS for i in range(len(labels))):
        return False
    try:
        tld = labels[-1].encode("idna").decode("ascii")
    except UnicodeError:
        return False
    return tld in known_tlds()


def default_port(security: SmtpSecurity) -> int:
    """The conventional port for `security`: 465 (SMTPS), 587 (submission) or 25."""
    return DEFAULT_PORTS[security]


@dataclass(frozen=True)
class SmtpConfig:
    """Where and how to connect, and who the mail is from.

    `security`:
    - `ssl`: implicit TLS from the first byte (SMTPS, usually 465);
    - `starttls`: plain connection upgraded to TLS before login (usually 587);
    - `none`: no encryption at all — only for a relay on the same host or network.

    Without a `username` the mailer does not log in, for relays that need none.

    `check_recipients` skips addresses whose domain cannot receive mail (see
    `is_deliverable_domain`); off only for a catch-all such as Mailpit in development.
    """

    host: str
    port: int
    security: SmtpSecurity
    sender: str
    username: str | None = None
    password: str | None = field(default=None, repr=False)
    timeout: float = 10.0
    check_recipients: bool = True


class Mailer:
    """Sends one message per call, on a fresh connection."""

    def __init__(self, config: SmtpConfig):
        self.config = config

    def build_message(
        self, to: str, subject: str, text: str, html: str | None = None
    ) -> EmailMessage:
        """A plain-text message, with an HTML alternative when `html` is given."""
        message = EmailMessage()
        message["From"] = self.config.sender
        message["To"] = to
        message["Subject"] = subject
        message["Date"] = formatdate(localtime=False)
        domain = parseaddr(self.config.sender)[1].rpartition("@")[2] or None
        message["Message-ID"] = make_msgid(domain=domain)
        message.set_content(text)
        if html is not None:
            message.add_alternative(html, subtype="html")
        return message

    def send(self, to: str, subject: str, text: str, html: str | None = None) -> None:
        """
        Send one message to one address, or raise `Unavailable`.

        `to` must be a single plain address. A list such as "a@x.org, b@y.org"
        would reach every address on it, past any cap that counts messages. Unless
        `check_recipients` is off, its domain must also be one that can receive
        mail: a reserved name or an unknown TLD would only bounce.
        """
        if not is_single_address(to):
            logger.warning("Email not sent: the recipient is not a single address")
            raise Unavailable("Servizio email non disponibile")
        if self.config.check_recipients and not is_deliverable_domain(to):
            domain = to.rpartition("@")[2]
            logger.warning(f"Email not sent: {domain} cannot receive mail")
            raise Unavailable("Servizio email non disponibile")
        message = self.build_message(to, subject, text, html)
        where = f"{self.config.host}:{self.config.port}"
        try:
            with self._connect() as smtp:
                if self.config.username:
                    smtp.login(self.config.username, self.config.password or "")
                smtp.send_message(message)
        except (smtplib.SMTPException, OSError) as e:
            # The server's reply goes to the log, for whoever runs the install; the
            # caller (and through it an API client) learns nothing about the setup.
            logger.warning(f"Email to {to} via {where} failed: {type(e).__name__}: {e}")
            raise Unavailable("Servizio email non disponibile") from None
        logger.info(f"Email '{subject}' sent to {to} via {where}")

    def _connect(self) -> smtplib.SMTP:
        config = self.config
        if config.security == "ssl":
            return smtplib.SMTP_SSL(
                config.host,
                config.port,
                timeout=config.timeout,
                context=tls_context(),
            )
        smtp = smtplib.SMTP(config.host, config.port, timeout=config.timeout)
        if config.security == "starttls":
            try:
                smtp.starttls(context=tls_context())
            except BaseException:
                smtp.close()
                raise
        return smtp
