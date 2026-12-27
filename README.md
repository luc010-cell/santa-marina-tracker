# Santa Marina Premium Family Tracker 2027

Zoekprofiel: uitsluitend Premium Family (4+1), aankomst 9–12 augustus 2027, vertrek 26 augustus 2027, minimaal 14 nachten, 2 volwassenen en kinderen van 6 en 10 jaar.

## Huidige technische fase
GitHub Actions start drie keer per dag een headless Chromium-browser. Die bezoekt de openbare boekingspagina's van PiNCAMP/ADAC, ANWB Camping en Campsited en legt zichtbare boekingsknoppen, datumvelden, formulieren en eventuele boekingsiframes vast in state.json. PiNCAMP krijgt een extra probe op de Premium Family-datumselector; DirectBooking.ro wordt toegevoegd als kandidaat met datum-, gasten- en kamertypevelden.

Deze stap brengt de boekingsflow in kaart. Een datum wordt pas als niet beschikbaar gemarkeerd wanneer de exacte Premium Family-kaart én de datumgebonden melding samen zijn aangetroffen. Algemene kalendermeldingen tellen niet als bewijs. De tracker claimt geen totaalprijzen zonder exact overeenkomende accommodatie, data en bezetting en voert geen boeking uit. PiNCAMP en ANWB lijken dezelfde inventaris te tonen; ze worden niet als onafhankelijke prijsaanbiedingen geteld. LuxCamp is toegevoegd als extra bron voor het Premium Family-aanbod. DirectBooking.ro is toegevoegd als aanvullende kandidaat-prijsbron. De zichtbare standaardprijs wordt alleen als listing-signaal opgeslagen en telt niet als prijs voor de gevraagde reisdata/bezettig.

## Planning
08:00, 14:00 en 20:00 UTC (10:00, 16:00 en 22:00 Nederlandse zomertijd).

## Volgende stap
Vervolg: de datum- en gastenstroom bij de boekingspartners verder valideren, betrouwbare exacte totaalprijzen vinden en een meldingsroute instellen. De officiële aanvraagpagina is alleen een contactformulier; de tracker vult dit niet automatisch in en verstuurt geen persoonsgegevens.

Geen persoonlijke sessiecodes of boekingslinks in de repository. De tracker plaatst of betaalt geen reserveringen.
