# Santa Marina Premium Family Tracker 2027

Zoekprofiel: uitsluitend Premium Family (4+1), aankomst 9–12 augustus 2027, vertrek 26 augustus 2027, minimaal 14 nachten, 2 volwassenen en kinderen van 6 en 10 jaar.

## Huidige technische fase
GitHub Actions start drie keer per dag een headless Chromium-browser. Die bezoekt de openbare boekingspagina's van PiNCAMP/ADAC, ANWB Camping en Campsited en legt zichtbare boekingsknoppen, datumvelden, formulieren en eventuele boekingsiframes vast in state.json. PiNCAMP krijgt een extra probe op de Premium Family-datumselector; DirectBooking.ro wordt toegevoegd als kandidaat met datum-, gasten- en kamertypevelden.

Deze stap brengt de echte boekingsflow in kaart. Hij claimt nog geen datumgebonden beschikbaarheid of totaalprijzen en voert geen boeking uit. PiNCAMP en ANWB lijken dezelfde inventaris te tonen; ze worden niet als onafhankelijke prijsaanbiedingen geteld. LuxCamp is toegevoegd als extra bron voor het Premium Family-aanbod. DirectBooking.ro is toegevoegd als aanvullende kandidaat-prijsbron. De zichtbare standaardprijs wordt alleen als listing-signaal opgeslagen en telt niet als prijs voor de gevraagde reisdata/bezettig.

## Planning
08:00, 14:00 en 20:00 UTC (10:00, 16:00 en 22:00 Nederlandse zomertijd).

## Volgende stap
Op basis van de gevonden datumvelden en boekingsflow de exacte verblijfsdata en bezetting invoeren bij PiNCAMP, DirectBooking.ro, LuxCamp en de officiële boekingsomgeving, en alleen een expliciet getoonde Premium Family totaalprijs vastleggen. Marktvergelijking volgt alleen voor aantoonbaar dezelfde accommodatie en voorwaarden.

Geen persoonlijke sessiecodes of boekingslinks in de repository. De tracker plaatst of betaalt geen reserveringen.
