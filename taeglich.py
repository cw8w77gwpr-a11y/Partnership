"""Wird vom systemd-Timer jeden Morgen um 8 Uhr aufgerufen (Teil 7b)."""
from datenbank import einrichten
from verschluesselung import schluessel_pruefen

einrichten()
schluessel_pruefen()

from meldungen import tagesupdate_senden   # noqa: E402

tagesupdate_senden()

from meilensteine import jahrestage_senden   # noqa: E402   (Teil 13c)

jahrestage_senden()
