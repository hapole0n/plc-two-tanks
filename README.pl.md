[English](README.md) | Polski

# plc-two-tanks

![Sieć drabinkowa z 2025 roku: prąd płynie przez styk niewłaściwego zbiornika, pompa się nie zatrzymuje i zbiornik 2 się przelewa](docs/assets/banner.webp)

[![CI](https://github.com/hapole0n/plc-two-tanks/actions/workflows/ci.yml/badge.svg)](https://github.com/hapole0n/plc-two-tanks/actions/workflows/ci.yml)
[![Licencja: MIT](https://img.shields.io/badge/license-MIT-000080)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.11%2B-008080)

W marcu 2025 napisaliśmy we trzech program drabinkowy na sterownik Siemens S7-1200, który napełnia dwa zbiorniki dwiema pompami. W sprawozdaniu widać sieć pompy 2 i z tego zrzutu ekranu jest tu przepisana. Sieci pompy 1 nie ma na żadnym obrazku, więc jest założona: to taki sam rysunek z zamienionymi zbiornikami.

Na zajęciach wejściami były przyciski, a wyjściami lampki. Lampki zapalały się tak, jak oczekiwaliśmy, więc w sprawozdaniu napisaliśmy, że program działa. Symulacja z dwoma zbiornikami miała pokazać, co się dzieje, gdy czujnik poziomu kłamie, ale żaden czujnik nie musi kłamać. Gdy zbiornik 1 traci więcej wody niż zbiornik 2, **zbiornik 2 przelewa się po 111 sekundach przy wszystkich czujnikach sprawnych**, a jeśli w brakującej sieci nie było błędu, po 134. Pompa zbiornika 2 patrzy na czujnik pełnego poziomu w zbiorniku 1.

W repozytorium jest symulator schematów drabinkowych zapisanych zwykłym tekstem, programy z 2025 roku, nowy program i przeszukanie wszystkich stanów, z którego wynika, że nowy program nie przelewa zbiornika niezależnie od tego, co mówi jeden dowolny czujnik.

## Czujnik się zacina

![Czujnik Pelny1 zaciął się na 0: po lewej program z 2025 roku przelewa zbiornik 2, po prawej nowy program zatrzymuje się i włącza alarm](docs/assets/stuck.webp)

Te same zbiorniki i ta sama usterka: czujnik "zbiornik 1 pełny" zawsze mówi nie, a nikt nie pobiera wody. Po lewej (pompa 1 z założoną siecią) pompa zbiornika 2 czeka na ten czujnik i po 100 sekundach przelewa swój zbiornik. Po prawej nowy program zatrzymuje pompę 1 po 45 sekundach powyżej połowy, przy 95 %, i włącza alarm. Zbiornik 2 pracuje normalnie. Zielonymi przewodami płynie prąd.

Nazwy są takie jak w 2025 roku: Polowa i Pelny to czujniki, a Zbiornik1 i Zbiornik2 to wyjścia pomp. W nowym programie doszły Nalewanie, Zrodlo (woda w źródle), Kasuj (przycisk kasowania alarmów) i Sprawdz (lampka, która prosi o obejrzenie czujnika połowy).

## Wszystkie 16 kombinacji

Cztery czujniki dają 16 kombinacji. Tak zachowuje się pompa 2 w programie z 2025 roku:

| Zbiornik 1 | Zbiornik 2 poniżej połowy | między połową a pełnym | pełny | pełny bez połowy, niemożliwe |
|---|---|---|---|---|
| poniżej połowy | pracuje | pracuje | **pracuje, przelew** | **pracuje, przelew** |
| pomiędzy | pracuje | pracuje | **pracuje, przelew** | stoi |
| pełny | pracuje | stoi | stoi | stoi |
| pełny bez połowy, niemożliwe | pracuje | stoi | stoi | **pracuje, przelew** |
| **Nowy program, zawsze** | pracuje | nalewa dalej do pełna | stoi | stoi, alarm |

W 4 z 8 kombinacji, w których zbiornik 2 zgłasza "pełny", jego pompa pracuje. Dwie z tych czterech mogą się zdarzyć przy sprawnych czujnikach.

W pozostałych 12 stary program ma rację. Zawsze napełnia zbiornik, w którym jest mniej niż połowa. Gdy oba zbiorniki tracą wodę równie szybko, są pełne w tej samej chwili i obie pompy się zatrzymują (pompa 1 z założoną siecią). Bez wciśniętego przycisku lampka pompy 2 świeci, a przy czterech wciśniętych gaśnie, czyli tak, jak powinna. Wśród kombinacji możliwych przy sprawnych czujnikach błąd widać dopiero wtedy, gdy wciśnięte są Polowa2 i Pelny2, a Pelny1 nie. Sprawozdanie nie podaje, które kombinacje sprawdziliśmy.

## Błąd

![Ekran z 17 marca 2025, sieć 2](docs/screens/network2_2025-03-17.png)

Pierwsza i trzecia gałąź kończą się stykiem Pelny1. Według sprawozdania pompy napełniają zbiorniki niezależnie od siebie, więc dla pompy zbiornika 2 powinien to być Pelny2. Po zmianie tych dwóch styków ([two_tanks_two_contacts.lad](programs/two_tanks_two_contacts.lad)) program działa dobrze dla każdej kombinacji, jaką mogą dać sprawne czujniki.

W sprawozdaniu jest tylko ta sieć. Plik z oboma zbiornikami mówi wprost, że jego sieć 1 jest założeniem ([two_tanks_2025_mirrored.lad](programs/two_tanks_2025_mirrored.lad)). Tabela 16 kombinacji od niej nie zależy i przelew też nie. Obok bezbłędnej sieci 1 zbiornik 2 przelewa się po 134 s zamiast po 111. Opisane niżej przeszukanie w ogóle nie potrzebuje sieci 1: zbiornik 1 może w nim być w każdej sekundzie pełny albo pusty, a przelew powstaje przy samej sieci 2.

## Pół godziny z każdą usterką

![17 sytuacji i trzy programy: który zbiornik się przelewa, który zostaje pusty i kiedy zgłasza to lampka](docs/assets/faults.png)

Każdy przebieg zaczyna się od dwóch pustych zbiorników. Zmiana dwóch styków naprawia normalną pracę, ale czujnik pełnego poziomu zacięty na 0 nadal kończy się przelewem.

Nowy program ma wadę. Gdy nie ufa czujnikom, zatrzymuje pompę i zbiornik opróżnia się, dopóki ktoś nie przyjdzie. Przy zaciętym czujniku połowy stary program utrzymuje wodę w obu zbiornikach, a nowy nie. Jeżeli czujnik połowy zatnie się na 1, pompa w ogóle nie rusza, a po 330 s lampka prosi, żeby ktoś obejrzał czujnik. Gdy zatnie się przy pełnym zbiorniku, poziom wynosi w tej chwili jeszcze 47 % przy odpływie 0,10 % na sekundę i 30,5 % przy 0,15. Przy największym odpływie, czyli 0,25, zbiornik jest już pusty.

![Poziomy w czasie dla obu programów, przy sprawnych czujnikach i przy jednym zaciętym](docs/assets/levels.png)

## Nowy program

![Sieci od 2 do 5 w pracy: nalewanie, zatrzymanie przy pełnym, czekanie na połowę, ponowne nalewanie i zatrzymanie, gdy źródło jest puste](docs/assets/cycle.webp)

[two_tanks_2026.lad](programs/two_tanks_2026.lad) zachowuje adresy czterech czujników i dwóch pomp. Dochodzą czujnik wody w źródle, przycisk i trzy lampki.

- Pompa rusza tylko poniżej połowy. Cokolwiek ją zatrzyma, powyżej połowy nie ruszy ponownie. W ciągu pół godziny, w której oba zbiorniki tracą wodę równie szybko, obie pompy razem startują 16 razy, a w programie z 2025 roku (sieć 1 założona) 5118 razy, bo tam poziom stoi przy czujniku i czujnik ciągle się przełącza. Połowa z tych 5118 startów to pompa 2, czyli sieć ze sprawozdania.
- Nalewanie ma dwa limity czasu: 80 s do połowy i 45 s od połowy do pełna. W jeden z nich trafia pompa, która nie ruszyła, pompa bez wody i czujnik poziomu zacięty na 0.
- "Pełny" bez "połowy" przez sekundę to alarm.
- Brak wody w źródle zatrzymuje obie pompy w tym samym cyklu.
- Alarm przetrwa zanik zasilania. Kasuje go tylko przycisk.
- Gdy poziom jest między czujnikami przez 330 s, a zbiornik nie jest napełniany, zapala się trzecia lampka, bo czujnik połowy mógł się zaciąć na 1. Lampka nie zatrzymuje żadnej pompy. Najwolniejsze zużycie wody w tych przebiegach trwa 300 s od pełnego do połowy, a przy wolniejszym lampka zapali się, chociaż nic się nie zepsuło.

Czas 45 sekund wynika z obliczenia. Najwolniejsze prawidłowe nalewanie od połowy do pełna trwa 40 s, a od połowy do brzegu pompa potrzebuje co najmniej 50 s.

### Przeszukanie wszystkich stanów

`laddersim prove` zaczyna od pustego zbiornika i próbuje wszystkiego: w każdej sekundzie odpływ jest zerowy albo największy, przycisk jest wciśnięty albo nie, drugi zbiornik jest pełny albo pusty, a jeden wybrany czujnik mówi dowolnie tak lub nie. Program odwiedza każdy stan, do którego mogą dojść sterownik i jeden zbiornik.

| Program | Kłamiący czujnik | Stany | Najwyższy poziom |
|---|---|---:|---:|
| 2025 | żaden | koniec przy pierwszym przelewie | przelew po 101 s |
| zmienione dwa styki | żaden | 651 | 80,75 % |
| zmienione dwa styki | Polowa2 | koniec przy pierwszym przelewie | przelew po 101 s |
| zmienione dwa styki | Pelny2 | koniec przy pierwszym przelewie | przelew po 101 s |
| 2026 | żaden | 2727 | 80,75 % |
| 2026 | Polowa2 | 29340 | 80,75 % |
| 2026 | Pelny2 | 29290 | 95,75 % |
| 2026 | Zrodlo | 28110 | 80,75 % |

Wystarczy jeden zbiornik, bo sieci obu zbiorników są takie same i wspólne mają tylko źródło i przycisk. Trzecia lampka jest pominięta, bo żadna inna sieć jej nie czyta. Jednego i drugiego pilnują testy.

## Jak to działa

```mermaid
flowchart LR
    T[plik .lad] --> P[parser: przewody i elementy]
    P --> S[cykl: odczyt wejść, sieci, zapis wyjść]
    S -->|pompy| W[dwa zbiorniki]
    W -->|prawdziwe poziomy| L[czujniki, jeden może kłamać]
    L --> S
    P --> E[eksport: tekst strukturalny]
    E --> I[interpreter]
    I -->|te same wyjścia?| S
```

Program jest rysunkiem w pliku tekstowym:

```text
NETWORK 4: tank 1: end of filling
|--[ Pelny1 ]--+--(R Nalewanie1 )--|
|--[/Zrodlo ]--+
|--[ Alarm1 ]--+
```

Parser znajduje przewody, numeruje je i ustawia elementy w takiej kolejności, że każdy styk stoi po wszystkim, co go zasila. Obsługuje styki zwierne i rozwierne, cewki, ustawianie i kasowanie, TON, TOF i CTU. Prąd płynie tylko od lewej do prawej, jak w S7-1200, więc gałąź nie zasili innej gałęzi od tyłu.

W jednym cyklu sterownik kopiuje wejścia, wykonuje sieci od pierwszej do ostatniej i oddaje wyjścia. Stan cewki widzą w tym samym cyklu sieci leżące niżej, a te powyżej dopiero w następnym. Testy sprawdzają jedno i drugie.

Te same programy w tekście strukturalnym leżą w [st/exported](st/exported). Nowy program jest też napisany drugi raz jako zwykły tekst strukturalny z IF ([st/two_tanks_2026.st](st/two_tanks_2026.st)). Mały interpreter uruchamia te pliki obok wersji drabinkowej na losowych wejściach, z cyklami od 20 ms do 5 s i z zanikami zasilania, i porównuje każde wyjście w każdym cyklu.

## Co poszło nie tak i co zmieniłem

| Gdzie | Błąd | Teraz |
|---|---|---|
| dwa zbiorniki, 2025 | dwa styki z adresem drugiego zbiornika, przelew przy sprawnych czujnikach | wykryła to tabela wszystkich kombinacji, pilnuje `tests/test_programs.py` |
| dwa zbiorniki, 2025 | próba na przyciskach, bez wody i bez listy kombinacji | 16 kombinacji, 17 sytuacji, wszystkie stany |
| silnik, 2025 | według sprawozdania muszą być zamknięte oba styki, na zdjęciu są równolegle, więc wystarczy jeden | [motor_2025.lad](programs/motor_2025.lad) i test |
| silnik z ustawianiem i kasowaniem, 2025 | według sprawozdania "start" ustawia wyjście, na [zdjęciu](docs/screens/motor_set_reset_2025-03-03.png) je kasuje: przycisk start zatrzymuje silnik | [motor_set_reset_2025.lad](programs/motor_set_reset_2025.lad) i test |
| to repozytorium | pierwsza wersja nowego programu milczała, gdy czujnik połowy zaciął się na 1 i zbiornik się opróżniał | lampka po 330 s, a test sprawdza, że zapala się w tych dwóch z 17 sytuacji i w żadnej innej |
| to repozytorium | przeszukanie obcinało poziom do brzegu przed porównaniem i nie zauważyło przelewu z 2025 roku | najpierw sprawdza brzeg, a test oczekuje przelewu po 101 s |

## Uruchomienie

```bash
git clone https://github.com/hapole0n/plc-two-tanks
cd plc-two-tanks
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[test]"
laddersim show two_tanks_2025 Polowa1 Polowa2 Pelny2
laddersim table
laddersim faults
laddersim prove
pytest
```

`show` rysuje sieć, w której podane wejścia mają wartość 1. Znak `=` to przewód pod napięciem:

```text
|==[ Polowa2 ]==[ Polowa1 ]==[/Pelny1 ]==+==( Zbiornik2 )==|
|==[/Polowa2 ]--[ Polowa1 ]--[/Pelny2 ]==+
|==[/Polowa1 ]--[ Polowa2 ]--[/Pelny1 ]==+
|==[/Polowa1 ]--[/Polowa2 ]==============+
```

`laddersim results` zapisuje wszystkie liczby z tej strony do [results.json](results.json). Obrazki wymagają `pip install -e ".[pictures]"` oraz `python tools/films.py` i `python tools/charts.py`. Filmy w pełnej jakości są w [wydaniu](https://github.com/hapole0n/plc-two-tanks/releases/latest).

## Struktura

```text
programs/       programy drabinkowe: 2025 z obrazków, 2026, z komentarzami
st/             te same programy w tekście strukturalnym
src/laddersim/  ladder (parser), plc (cykl), st, plant (zbiorniki), check (usterki, przeszukanie), wiersz poleceń
tests/          91 testów
docs/screens/   dwa obrazki ekranu z 2025 roku, przycięte do sieci
coursework/     trzy obrazki z dwóch sprawozdań, bez zmian
tools/          filmy i wykresy
```

## Ograniczenia

- Nowy program działał tylko w tym symulatorze, nie na sterowniku i nie w TIA Portal. Tekst strukturalny jest zgodny z zapisem IEC 61131-3 z adresami w deklaracjach. TIA Portal trzyma zmienne w osobnej tabeli, więc nie przyjmie tych plików bez zmian.
- Zbiorniki to model z przyjętymi liczbami: pompa podnosi poziom o 1 % wysokości na sekundę, odpływa najwyżej 0,25 %, czujniki są na 50 i 80 %. Inny zbiornik wymaga innych czasów.
- Czujniki w modelu przełączają się dokładnie na jednym poziomie. Prawdziwy pływak wyłącza się trochę niżej, więc stary program uruchamiałby pompy rzadziej niż tutaj.
- Kłamać może jeden czujnik, nie dwa. Żaden program nie pomoże, gdy stycznik pompy się nie rozłącza: zbiornik się wtedy przelewa, co widać w ostatnim wierszu obrazka. Potrzebny jest drugi stycznik albo rura przelewowa.
- Liczniki i TOF są przetestowane, ale żaden z programów ich nie używa.

Pomysły na później: strona, na której można zepsuć czujniki w przeglądarce, trzeci czujnik, który wykryje zacięty czujnik połowy, oraz czujniki pełnego poziomu ze stykiem rozwiernym, dla których przerwany przewód oznacza "pełny".

## O projekcie

Laboratorium z przedmiotu Podstawy automatyzacji, Politechnika Lubelska, 3 i 17 marca 2025. Zespół: Oleh Kropyva, Illia Lipsha, Krzysztof Lisek. Symulator i nowy program powstały w grudniu 2026.

Pliki z `coursework/` trafiły do gita w grudniu 2026, a każdy commit ma datę sprawozdania, z którego pochodzi obrazek. Cała reszta ma datę dnia, w którym powstała, także programy z 2025 roku, przepisane z obrazków. Samych sprawozdań tu nie ma, bo widać w nich sieć i foldery laboratorium.

S7-1200 i TIA Portal to nazwy produktów firmy Siemens. Projekt nie jest z nią związany. Kod jest na [licencji MIT](LICENSE), czcionki w `tools/style/fonts` na SIL Open Font License.

Kontakt: mail@kropyva.com
