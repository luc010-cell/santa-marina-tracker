# Santa Marina Premium Family Tracker 2027

## Zoekprofiel
- Uitsluitend Premium Family (4+1)
- Aankomst flexibel van 9 t/m 12 augustus 2027
- Vertrek vast op 26 augustus 2027
- Minimaal 14 nachten
- 2 volwassenen en kinderen van 6 en 10 jaar
- Drie controles per dag

## Werking huidige versie
De checker bezoekt openbare accommodatiepagina's van PiNCAMP/ADAC, ANWB Camping en Campsited en controleert of Premium Family nog op de pagina vermeld staat. De uitkomst wordt opgeslagen in state.json en door het dashboard getoond.

**Belangrijke beperking:** een vermelding van de accommodatie is geen bewijs van beschikbaarheid voor de opgegeven reisdata. De huidige versie haalt nog geen live beschikbaarheid of totaalprijzen op en verstuurt nog geen meldingen. Dit wordt pas geactiveerd als de datumgestuurde boekingsresultaten betrouwbaar en toegestaan uitleesbaar blijken.

## Workflow
GitHub Actions draait drie keer per dag: 08:00, 14:00 en 20:00 UTC. Dit is in Nederlandse zomertijd 10:00, 16:00 en 22:00.

## Volgende technische stap
Onderzoeken of de datumselectie en totaalprijs van de drie aanbieders via hun openbare boekingsflow betrouwbaar te benaderen zijn. Alleen identieke Premium Family (4+1)-boekingen met dezelfde data en bezetting worden vergeleken.

## Veiligheid
Geen persoonlijke PHOBS sessiecodes of boekingslinks in de repository. De tracker plaatst of betaalt geen reserveringen.
