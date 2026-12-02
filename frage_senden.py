"""Wird vom systemd-Timer jeden Morgen um 6 Uhr aufgerufen (Teil 7c)."""
from datenbank import einrichten
from verschluesselung import schluessel_pruefen

einrichten()
schluessel_pruefen()

from fragen import frage_senden, pool_laden   # noqa: E402

pool_laden()
frage_senden()
