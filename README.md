# Santa Marina Booking Tracker 2027

## Inbegrepen
- Mobiele dashboardpagina in `public/index.html`
- GitHub Actions-workflow met drie geplande runs per dag
- Checker die de gewenste reisgegevens klaarzet en veilig `NOT_CONNECTED` meldt zolang er geen officiële API/feed is

## Belangrijk
Dit pakket is een startklare basis, geen werkende live boekingskoppeling. Er is geen geverifieerde publieke API-specificatie beschikbaar in dit project. De workflow mag pas echte beschikbaarheid opvragen wanneer Santa Marina/PHOBS een geautoriseerde API, feed of integratiedocumentatie verstrekt.

## Gratis publiceren zonder eigen server
1. Maak een gratis GitHub-account aan.
2. Maak een nieuwe repository, bijvoorbeeld `santa-marina-tracker`.
3. Upload alle bestanden uit deze map.
4. Ga naar **Settings → Pages** en kies **Deploy from a branch**, branch `main`, map `/public`.
5. Ga naar **Actions** en schakel workflows in.
6. De dashboardwebsite verschijnt op `https://JOUW-GITHUB-NAAM.github.io/santa-marina-tracker/`.

## Automatische controles
De workflow draait om 08:00, 14:00 en 20:00 UTC. GitHub Actions gebruikt UTC; in de Nederlandse zomertijd is dit 10:00, 16:00 en 22:00. In de winter is dit 09:00, 15:00 en 21:00.
De checker logt `NOT_CONNECTED` zolang `SANTA_MARINA_API_URL` niet is ingesteld.

Als de camping een officiële API/feed verstrekt:
- voeg in GitHub **Settings → Secrets and variables → Actions** de secret `SANTA_MARINA_API_URL` toe;
- voeg eventueel `SANTA_MARINA_API_TOKEN` toe;
- pas daarna `checker.py` aan op basis van de echte documentatie en test de response.

## Reisprofiel
Aankomst 2027-08-09; vertrek 2027-08-26; Premium Family; 2 volwassenen; 2 kinderen (6 en 10); geen privézwembad vereist; geen vast budget.

Geen boeking wordt automatisch bevestigd of betaald.
