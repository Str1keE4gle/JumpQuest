"""
Sterowanie:
    Strzałki lewo/prawo (lub A/D) - ruch
    Spacja / strzałka w górę / W  - skok
    Mysz                          - menu, okno wyniku, przyciski
    Enter                         - w oknie wyniku: następny poziom,
                                    po przegranej: spróbuj ponownie
    Esc                           - powrót do menu głównego
"""

import asyncio   #pygbag (gra w przeglądarce)
import json
import math
import os
import sys
import pygame

if sys.platform == "emscripten":
    FOLDER_GRY = "."
else:
    FOLDER_GRY = os.path.dirname(os.path.abspath(__file__))

pygame.init()


# USTAWIENIA

SZEROKOSC = 800
WYSOKOSC = 600
ROZMIAR = 40          
FPS = 60

PREDKOSC = 5          
GRAWITACJA = 0.8      
SILA_SKOKU = -17      # im mniejsza (bardziej ujemna) liczba, tym wyższy skok
DYSTANS_WROGA = 40    
LICZBA_ZYC = 3        

# --- punkty i gwiazdki ---
PUNKTY_MONETA = 10
PUNKTY_WROG = 100
PUNKTY_LATAJACY = 150
BONUS_META = 500

# --- latający wróg ---
PREDKOSC_LATAJACEGO = 2
DYSTANS_LATAJACEGO = 80     # ile pikseli lata w lewo i w prawo
CO_ILE_STRZAL = 110         # co ile klatek strzela
PREDKOSC_POCISKU = 5
POCISK_W, POCISK_H = 12, 18

# --- znikające bloki (czasy w klatkach, 60 klatek = 1 sekunda) ---
ZNIKAJACY_WIDOCZNY = 180        # tyle blok jest widoczny
ZNIKAJACY_OSTRZEZENIE = 50      # w ostatnich klatkach widoczności blok migocze
ZNIKAJACY_ZNIKNIETY = 90        # tyle czasu go nie ma

ekran = pygame.display.set_mode((SZEROKOSC, WYSOKOSC))
pygame.display.set_caption("JumpQuest")
zegar = pygame.time.Clock()
mala_czcionka = pygame.font.Font(None, 26)
czcionka_przycisk = pygame.font.Font(None, 30)
czcionka = pygame.font.Font(None, 36)
srednia_czcionka = pygame.font.Font(None, 48)
duza_czcionka = pygame.font.Font(None, 72)



# POZIOMY
# Każdy poziom to lista 15 napisów (15 rzędów * 40 px = 600 px).
#   #  - ziemia / platforma     C - moneta
#   ^  - kolce (zabijają)       E - wróg
#   P  - miejsce startu gracza  F - meta (flaga)
#   $  - drewno                 & - podziemia
#   B  - latający wróg strzelający w dół (używany od poziomu 5)
#   T  - znikający blok (używany od poziomu 8)
# Spacja = puste miejsce.

POZIOM_1 = [
    "",
    "",
    "",
    "",
    "",
    "",
    "",
    "",
    "",
    "               CCC",
    "               $$$          $$$",
    "",
    " P      C   E     C           E  C   F",
    "##############  ########################",
    "&&&&&&&&&&&&&&  &&&&&&&&&&&&&&&&&&&&&&&&",
]

POZIOM_2 = [
    "",
    "",
    "",
    "",
    "",
    "",
    "",
    "",
    "              CCC",
    "              $$$",
    "",
    "        CC           CC",
    " P   ^     E       ^      E      ^     E       F",
    "########  ####   ####   #####  ####   ####   #####",
    "&&&&&&&&  &&&&   &&&&   &&&&&  &&&&   &&&&   &&&&&",
]


# --- narzędzia do budowania nowych poziomów ---
def rzad(opis="", baza=""):
    """
    Buduje jeden rząd planszy z krótkiego opisu.
    Opis to lista wpisów "znak@kolumna" lub "znak@od-do", np. "P@1 E@6 C@10-12".
    Kolumny liczymy od zera. 'baza' to napis, na którym kładziemy znaki.
    """
    pola = {}
    for wpis in opis.split():
        znak, miejsce = wpis.split("@")
        if "-" in miejsce:
            od, do = (int(x) for x in miejsce.split("-"))
        else:
            od = do = int(miejsce)
        for kolumna in range(od, do + 1):
            pola[kolumna] = znak
    dlugosc = max([len(baza)] + [k + 1 for k in pola])
    return "".join(pola.get(k, baza[k] if k < len(baza) else " ") for k in range(dlugosc))


def zloz_poziom(rzedy, odcinki):
    """
    Składa poziom z 15 rzędów.
    rzedy   - słownik {numer_rzędu: opis} (rzędy 0-12 to powietrze nad ziemią,
              rząd 12 to ten, po którym chodzi gracz; rzędy 13 i 14 to ziemia
              i podziemia, na które też można coś dołożyć, np. znikające mosty)
    odcinki - na przemian długość kawałka ziemi i długość dziury,
              np. (12, 3, 10) = 12 kafelków ziemi, 3 dziury, 10 ziemi
    """
    ziemia = ""
    podziemia = ""
    for i, dlugosc in enumerate(odcinki):
        ziemia += ("#" if i % 2 == 0 else " ") * dlugosc
        podziemia += ("&" if i % 2 == 0 else " ") * dlugosc
    plansza = [rzad(rzedy.get(i, "")) for i in range(13)]
    plansza.append(rzad(rzedy.get(13, ""), ziemia))
    plansza.append(rzad(rzedy.get(14, ""), podziemia))
    return plansza


# Poziom 3: więcej dziur, drewniane platformy z monetami
POZIOM_3 = zloz_poziom({
    9:  "C@20-22 C@32-34",
    10: "C@12-14 $@20-22 C@25-27 $@32-34 C@36-38",
    12: "P@1 E@6 E@19 E@31 ^@41 C@42 C@44 F@48",
}, (12, 3, 10, 3, 8, 3, 11))

# Poziom 4: kolce i kamienie w szerokich dziurach
POZIOM_4 = zloz_poziom({
    9:  "C@24-26",
    10: "C@8-10 C@18-19 $@24-26 C@27-29 C@37-38 C@47-49",
    12: "P@1 ^@4 E@13 $@18-19 ^@23 E@32 $@37-38 ^@42 E@44 ^@52 F@54",
}, (8, 3, 6, 4, 6, 3, 6, 4, 7, 3, 6))

# Poziom 5: pierwszy latający wróg (B)
POZIOM_5 = zloz_poziom({
    7:  "B@9 B@28 B@41",
    9:  "C@16-18",
    10: "C@10-12 $@16-18 C@22-24 C@34-36",
    12: "P@1 E@15 E@30 C@40 ^@43 C@45 F@47",
}, (10, 3, 9, 3, 9, 3, 12))

# Poziom 6: latający wrogowie na różnych wysokościach
POZIOM_6 = zloz_poziom({
    6:  "B@24 B@44",
    7:  "B@14 B@34 B@53",
    9:  "C@30-32",
    10: "C@7-9 C@18-20 C@27-29 $@30-32 C@37-39 C@46-48",
    12: "P@1 ^@4 E@13 E@23 ^@25 E@33 ^@42 E@52 ^@55 F@57",
}, (7, 3, 8, 3, 6, 3, 7, 3, 6, 3, 10))

# Poziom 7: drewniane schody w górę i latający wrogowie
POZIOM_7 = zloz_poziom({
    5:  "B@25",
    7:  "B@12 B@36 B@52",
    8:  "C@24-26",
    9:  "$@24-26",
    10: "C@14-16 $@21-22 C@29-31 C@42-44",
    11: "$@18-19",
    12: "P@1 E@8 ^@11 E@27 E@35 ^@38 ^@40 E@50 ^@53 F@58",
}, (14, 3, 12, 3, 10, 3, 15))

# Poziom 8: pierwsze znikające bloki (T) - mosty nad dziurami
POZIOM_8 = zloz_poziom({
    7:  "B@20 B@44",
    9:  "C@16-18 C@28-30",
    10: "C@10-13 T@16-18 C@22-25 T@28-30 C@34-37",
    12: "P@1 E@5 E@17 E@29 ^@41 E@46 F@53",
    13: "T@10-13 T@22-25 T@34-37",
}, (10, 4, 8, 4, 8, 4, 17))

# Poziom 9: długie znikające mosty
POZIOM_9 = zloz_poziom({
    5:  "B@26",
    7:  "B@15 B@36 B@50",
    9:  "C@47-49",
    10: "C@8-12 C@19-22 C@29-33 C@40-43 $@47-49",
    12: "P@1 E@5 ^@15 E@25 ^@36 E@47 ^@52 F@58",
    13: "T@8-12 T@19-22 T@29-33 T@40-43",
}, (8, 5, 6, 4, 6, 5, 6, 4, 16))

# Poziom 10: znikające kamienie w dziurach
POZIOM_10 = zloz_poziom({
    5:  "B@38",
    7:  "B@10 B@28 B@48",
    9:  "C@24-26",
    10: "C@9-12 C@19-22 T@24-26 C@31-34 C@41-44",
    12: "P@1 E@4 T@10-11 ^@15 T@20-21 E@26 T@32-33 ^@37 T@42-43 E@50 ^@55 F@60",
}, (9, 4, 6, 4, 8, 4, 6, 4, 17))

# Poziom 11: małe wysepki połączone znikającymi mostami
POZIOM_11 = zloz_poziom({
    5:  "B@28",
    7:  "B@5 B@20 B@36 B@50 B@60",
    10: "C@7-9 C@15-17 C@23-25 C@31-33 C@39-41 C@44-46",
    11: "T@44-46",
    12: "P@1 E@4 ^@12 ^@20 E@28 ^@36 E@47 ^@52 E@57 ^@61 F@64",
    13: "T@7-9 T@15-17 T@23-25 T@31-33 T@39-41",
}, (7, 3, 5, 3, 5, 3, 5, 3, 5, 3, 24))

# Poziom 12: finał - wszystko naraz
POZIOM_12 = zloz_poziom({
    5:  "B@21 B@39",
    7:  "B@12 B@30 B@47 B@61",
    9:  "C@62-64 C@66-68",
    10: "C@6-9 C@15-17 C@24-27 C@33-35 C@42-45 C@51-53 $@62-64 T@66-68",
    12: "P@1 ^@12 E@20 ^@30 E@38 ^@48 E@58 ^@63 E@66 F@70",
    13: "T@6-9 T@24-27 T@42-45",
}, (6, 4, 5, 3, 6, 4, 5, 3, 6, 4, 5, 3, 18))

POZIOMY = [POZIOM_1, POZIOM_2, POZIOM_3, POZIOM_4, POZIOM_5, POZIOM_6,
           POZIOM_7, POZIOM_8, POZIOM_9, POZIOM_10, POZIOM_11, POZIOM_12]



# UKŁAD MENU I OKIEN (prostokąty przycisków)

KAFELEK_W = 100        # rozmiar przycisku poziomu w menu
ODSTEP = 20
W_RZEDZIE = 6          # 6 przycisków w rzędzie, czyli 12 poziomów to 2 rzędy
MENU_X = (SZEROKOSC - (W_RZEDZIE * KAFELEK_W + (W_RZEDZIE - 1) * ODSTEP)) // 2
MENU_Y = 200

PRZYCISKI_POZIOMOW = [
    pygame.Rect(MENU_X + (i % W_RZEDZIE) * (KAFELEK_W + ODSTEP),
                MENU_Y + (i // W_RZEDZIE) * (KAFELEK_W + ODSTEP),
                KAFELEK_W, KAFELEK_W)
    for i in range(len(POZIOMY))
]

PANEL = pygame.Rect(170, 130, 460, 340)             # okno wyniku / końca gry
PRZYCISK_LEWY = pygame.Rect(190, 395, 200, 50)      # "Menu"
PRZYCISK_PRAWY = pygame.Rect(410, 395, 200, 50)     # "Następny poziom" / "Jeszcze raz"

nakladka = pygame.Surface((SZEROKOSC, WYSOKOSC), pygame.SRCALPHA)
nakladka.fill((0, 0, 0, 150))



# ANIMACJE

class Animacja:
   

    def __init__(self, klatki, czas_klatki=8):
        self.klatki = klatki
        self.czas_klatki = czas_klatki      

    def klatka(self, tik):
        return self.klatki[(tik // self.czas_klatki) % len(self.klatki)]



# FUNKCJE POMOCNICZE

def _wczytaj_plik(nazwa, szerokosc, wysokosc):
    """Wczytuje i skaluje obrazek z folderu 'grafiki'. Zwraca None, gdy pliku nie ma."""
    sciezka = os.path.join(FOLDER_GRY, "grafiki", nazwa)
    if os.path.exists(sciezka):
        obraz = pygame.image.load(sciezka).convert_alpha()
        return pygame.transform.scale(obraz, (szerokosc, wysokosc))
    return None


def wczytaj_obrazek(nazwa, kolor, szerokosc=ROZMIAR, wysokosc=ROZMIAR):
    """Wczytuje obrazek z folderu 'grafiki'. Jeśli go nie ma - tworzy kolorowy kwadrat."""
    obraz = _wczytaj_plik(nazwa, szerokosc, wysokosc)
    if obraz is not None:
        return obraz
    print("Nie znaleziono obrazka:", os.path.join(FOLDER_GRY, "grafiki", nazwa))
    obraz = pygame.Surface((szerokosc, wysokosc))
    obraz.fill(kolor)
    return obraz


def wczytaj_animacje(nazwa_bazowa, zapasowy_obraz, szerokosc, wysokosc, czas_klatki=8):
    klatki = []
    numer = 0
    while True:
        obraz = _wczytaj_plik(f"{nazwa_bazowa}_{numer}.png", szerokosc, wysokosc)
        if obraz is None:
            break
        klatki.append(obraz)
        numer += 1
    if not klatki:
        if zapasowy_obraz is None:
            return None
        klatki = [zapasowy_obraz]
    return Animacja(klatki, czas_klatki)


def wczytaj_poziom(numer):
    """Zamienia napisy z planszy na listy prostokątów (pygame.Rect)."""
    plansza = POZIOMY[numer]
    poziom = {
        "podziemia": [],
        "drewno": [],
        "ziemia": [],
        "monety": [],
        "kolce": [],
        "wrogowie": [],
        "latajace": [],      # latający wrogowie (B)
        "pociski": [],       # pociski wystrzelone przez latających wrogów
        "znikajace": [],     # znikające bloki (T)
        "start": (0, 0),
        "meta": None,
        "szerokosc": max(len(linia) for linia in plansza) * ROZMIAR,
        "monet_razem": 0,    # ile monet jest w poziomie (do liczenia gwiazdek)
    }

    grupa = 0    # numer grupy znikających bloków (sąsiednie bloki znikają razem)
    for rzad_nr, linia in enumerate(plansza):
        for kolumna, znak in enumerate(linia):
            x = kolumna * ROZMIAR
            y = rzad_nr * ROZMIAR
            prostokat = pygame.Rect(x, y, ROZMIAR, ROZMIAR)

            if znak == "#":
                poziom["ziemia"].append(prostokat)
            elif znak == "&":
                poziom["podziemia"].append(prostokat)
            elif znak == "$":
                poziom["drewno"].append(prostokat)
            elif znak == "C":
                poziom["monety"].append(prostokat)
                poziom["monet_razem"] += 1
            elif znak == "^":
                poziom["kolce"].append(prostokat)
            elif znak == "E":
                poziom["wrogowie"].append({"rect": prostokat, "start_x": x, "kierunek": 1})
            elif znak == "B":
                poziom["latajace"].append({
                    "rect": prostokat, "start_x": x, "kierunek": 1,
                    "licznik": (kolumna * 37) % CO_ILE_STRZAL,   # żeby nie strzelały równo
                })
            elif znak == "T":
                if kolumna == 0 or linia[kolumna - 1] != "T":
                    grupa += 1                                    # zaczyna się nowa grupa
                poziom["znikajace"].append({
                    "rect": prostokat,
                    "widoczny": True,
                    "timer": (grupa % 3) * 50,                    # grupy mają różne fazy
                })
            elif znak == "P":
                poziom["start"] = (x, y)
            elif znak == "F":
                poziom["meta"] = prostokat

    return poziom


def stworz_gracza(start):
    """Tworzy prostokąt gracza w miejscu startu."""
    gracz = pygame.Rect(0, 0, 30, 38)
    gracz.x = start[0] + 5
    gracz.bottom = start[1] + ROZMIAR
    return gracz


def aktualizuj_znikajace(znikajace, gracz):
    """Przełącza znikające bloki: widoczny -> zniknięty -> widoczny (w tym samym miejscu)."""
    for blok in znikajace:
        blok["timer"] += 1
        if blok["widoczny"]:
            if blok["timer"] >= ZNIKAJACY_WIDOCZNY:
                blok["widoczny"] = False
                blok["timer"] = 0
        else:
            # blok nie pojawi się "w" graczu - czeka, aż gracz zejdzie z jego miejsca
            if blok["timer"] >= ZNIKAJACY_ZNIKNIETY and not gracz.colliderect(blok["rect"]):
                blok["widoczny"] = True
                blok["timer"] = 0


def ruch_i_kolizje(gracz, vx, vy, bloki):
    # --- ruch poziomy ---
    gracz.x += vx
    for blok in bloki:
        if gracz.colliderect(blok):
            if vx > 0:
                gracz.right = blok.left    # uderzył w ścianę z lewej strony
            elif vx < 0:
                gracz.left = blok.right    # uderzył w ścianę z prawej strony

    # --- ruch pionowy ---
    gracz.y += vy
    nowe_vy = vy
    for blok in bloki:
        if gracz.colliderect(blok):
            if vy > 0:
                gracz.bottom = blok.top    # spadł na platformę
            elif vy < 0:
                gracz.top = blok.bottom    # uderzył głową w sufit
            nowe_vy = 0

    na_ziemi = False
    pod_nogami = gracz.move(0, 1)
    for blok in bloki:
        if pod_nogami.colliderect(blok):
            na_ziemi = True

    if na_ziemi and nowe_vy > 0:
        nowe_vy = 0    # stoimy na ziemi, więc nie ma już prędkości spadania

    return nowe_vy, na_ziemi



# ZAPIS POSTĘPU

PLIK_ZAPISU = os.path.join(FOLDER_GRY, "zapis.json")
KLUCZ_ZAPISU = "moja_platformowka_zapis"


def zapisz_postep(odblokowane, gwiazdki):
    """Zapisuje liczbę odblokowanych poziomów i gwiazdki za każdy poziom."""
    dane = json.dumps({"odblokowane": odblokowane, "gwiazdki": gwiazdki})
    try:
        if sys.platform == "emscripten":
            from platform import window
            window.localStorage.setItem(KLUCZ_ZAPISU, dane)
        else:
            with open(PLIK_ZAPISU, "w", encoding="utf-8") as plik:
                plik.write(dane)
    except Exception as blad:
        print("Nie udało się zapisać postępu:", blad)


def wczytaj_postep():
    """Wczytuje zapis. Gdy go nie ma albo jest uszkodzony - zaczynamy od zera."""
    liczba = len(POZIOMY)
    domyslny = (1, [0] * liczba)
    try:
        if sys.platform == "emscripten":
            from platform import window
            surowe = window.localStorage.getItem(KLUCZ_ZAPISU)
        elif os.path.exists(PLIK_ZAPISU):
            with open(PLIK_ZAPISU, "r", encoding="utf-8") as plik:
                surowe = plik.read()
        else:
            surowe = None
        if not surowe:
            return domyslny

        dane = json.loads(surowe)
        odblokowane = max(1, min(int(dane["odblokowane"]), liczba))
        gwiazdki = [max(0, min(int(g), 3)) for g in dane["gwiazdki"]]
        gwiazdki = (gwiazdki + [0] * liczba)[:liczba]
        return odblokowane, gwiazdki
    except Exception as blad:
        print("Nie udało się wczytać postępu:", blad)
        return domyslny


def oblicz_gwiazdki(punkty, monet_razem):
    """Zamienia punkty zdobyte w poziomie na liczbę gwiazdek (1-3)."""
    wartosc_monet = PUNKTY_MONETA * monet_razem
    if punkty >= BONUS_META + wartosc_monet:
        return 3
    if punkty >= BONUS_META + wartosc_monet // 2:
        return 2
    return 1


def obroc(obraz, kierunek):
    """Odbija obrazek w poziomie, gdy postać idzie w lewo (kierunek < 0)."""
    if kierunek < 0:
        return pygame.transform.flip(obraz, True, False)
    return obraz



# FUNKCJE RYSUJĄCE

def napis_na_srodku(tekst, rzad_y, czcionka_uzyta, kolor=(255, 255, 255)):
    """Wypisuje tekst wyśrodkowany na ekranie."""
    obraz = czcionka_uzyta.render(tekst, True, kolor)
    ekran.blit(obraz, (SZEROKOSC // 2 - obraz.get_width() // 2, rzad_y))


def rysuj_gwiazdke(srodek, promien, pelna):
    """Rysuje gwiazdkę: żółtą (zdobytą) albo szarą (niezdobytą)."""
    punkty = []
    for i in range(10):
        kat = -math.pi / 2 + i * math.pi / 5
        r = promien if i % 2 == 0 else promien * 0.45
        punkty.append((srodek[0] + r * math.cos(kat), srodek[1] + r * math.sin(kat)))
    pygame.draw.polygon(ekran, (255, 205, 0) if pelna else (95, 95, 95), punkty)
    pygame.draw.polygon(ekran, (70, 50, 0) if pelna else (50, 50, 50), punkty, 2)


def rysuj_klodke(srodek):
    """Rysuje kłódkę na zablokowanym poziomie."""
    cx, cy = srodek
    pygame.draw.arc(ekran, (40, 40, 40), pygame.Rect(cx - 10, cy - 20, 20, 26), 0, math.pi, 4)
    pygame.draw.rect(ekran, (50, 50, 50), pygame.Rect(cx - 16, cy - 4, 32, 24), border_radius=4)
    pygame.draw.circle(ekran, (170, 170, 170), (cx, cy + 8), 3)


def rysuj_przycisk(prostokat, tekst, mysz, aktywny=True):
    """Rysuje zwykły przycisk (podświetla się po najechaniu myszą)."""
    if not aktywny:
        kolor = (110, 110, 110)
    elif prostokat.collidepoint(mysz):
        kolor = (100, 170, 230)
    else:
        kolor = (60, 120, 180)
    pygame.draw.rect(ekran, kolor, prostokat, border_radius=10)
    pygame.draw.rect(ekran, (20, 20, 40), prostokat, 3, border_radius=10)
    obraz = czcionka_przycisk.render(tekst, True, (255, 255, 255) if aktywny else (170, 170, 170))
    ekran.blit(obraz, (prostokat.centerx - obraz.get_width() // 2,
                       prostokat.centery - obraz.get_height() // 2))


def rysuj_menu(odblokowane, gwiazdki, mysz):
    """Menu główne: 12 poziomów w 2 rzędach po 6. Zablokowane są szare z kłódką."""
    ekran.blit(tlo, (0, 0))
    napis_na_srodku("WYBIERZ POZIOM", 70, duza_czcionka, (30, 30, 60))
    napis_na_srodku("Ukończ poziom, aby odblokować następny", 135, czcionka, (30, 30, 60))

    for i, prostokat in enumerate(PRZYCISKI_POZIOMOW):
        odblokowany = i < odblokowane
        if odblokowany:
            kolor = (100, 170, 230) if prostokat.collidepoint(mysz) else (60, 120, 180)
        else:
            kolor = (120, 120, 120)
        pygame.draw.rect(ekran, kolor, prostokat, border_radius=12)
        pygame.draw.rect(ekran, (20, 20, 40), prostokat, 3, border_radius=12)

        if odblokowany:
            numer = srednia_czcionka.render(str(i + 1), True, (255, 255, 255))
            ekran.blit(numer, (prostokat.centerx - numer.get_width() // 2, prostokat.y + 16))
            for k in range(3):
                rysuj_gwiazdke((prostokat.centerx + (k - 1) * 28, prostokat.bottom - 24),
                               10, k < gwiazdki[i])
        else:
            rysuj_klodke(prostokat.center)

    napis_na_srodku(f"Gwiazdki: {sum(gwiazdki)} / {3 * len(POZIOMY)}", 500, czcionka, (30, 30, 60))


def rysuj_swiat(poziom, gracz, kamera_x, zwrot, stan_anim, tik_gracza, tik):
    """Rysuje cały poziom: kafelki, wrogów, pociski, gracza."""
    ekran.blit(tlo, (0, 0))

    for blok in poziom["ziemia"]:
        ekran.blit(obraz_ziemi, (blok.x - kamera_x, blok.y))
    for blok in poziom["drewno"]:
        ekran.blit(obraz_drewno, (blok.x - kamera_x, blok.y))
    for blok in poziom["podziemia"]:
        ekran.blit(obraz_podziemia, (blok.x - kamera_x, blok.y))

    # znikające bloki: tuż przed zniknięciem migoczą, a gdy ich nie ma - widać cienki zarys
    for blok in poziom["znikajace"]:
        pozycja = (blok["rect"].x - kamera_x, blok["rect"].y)
        if blok["widoczny"]:
            ostrzega = blok["timer"] >= ZNIKAJACY_WIDOCZNY - ZNIKAJACY_OSTRZEZENIE
            if ostrzega and (tik // 5) % 2 == 0:
                continue    # migotanie
            animacja = (anim_znikajacy_ostrz or anim_znikajacy) if ostrzega else anim_znikajacy
            ekran.blit(animacja.klatka(tik), pozycja)
        else:
            pygame.draw.rect(ekran, (200, 210, 255),
                             pygame.Rect(pozycja, (ROZMIAR, ROZMIAR)), 1)

    for moneta in poziom["monety"]:
        ekran.blit(obraz_monety, (moneta.x - kamera_x, moneta.y))
    for kolec in poziom["kolce"]:
        ekran.blit(obraz_kolcow, (kolec.x - kamera_x, kolec.y))
    for wrog in poziom["wrogowie"]:
        obraz = obroc(anim_wroga.klatka(tik), wrog["kierunek"])
        ekran.blit(obraz, (wrog["rect"].x - kamera_x, wrog["rect"].y))
    for lat in poziom["latajace"]:
        obraz = obroc(anim_latajacego.klatka(tik), lat["kierunek"])
        ekran.blit(obraz, (lat["rect"].x - kamera_x, lat["rect"].y))
    for pocisk in poziom["pociski"]:
        ekran.blit(anim_pocisku.klatka(tik), (pocisk.x - kamera_x, pocisk.y))
    if poziom["meta"] is not None:
        ekran.blit(anim_mety.klatka(tik), (poziom["meta"].x - kamera_x, poziom["meta"].y))

    obraz = obroc(animacje_gracza[stan_anim].klatka(tik_gracza), zwrot)
    ekran.blit(obraz, (gracz.x - kamera_x, gracz.y))


def rysuj_panel(tytul, kolor_tytulu):
    """Przyciemnia ekran i rysuje tło okienka (wynik / koniec gry)."""
    ekran.blit(nakladka, (0, 0))
    pygame.draw.rect(ekran, (40, 50, 80), PANEL, border_radius=16)
    pygame.draw.rect(ekran, (230, 230, 240), PANEL, 4, border_radius=16)
    napis_na_srodku(tytul, PANEL.y + 22, srednia_czcionka, kolor_tytulu)



# GRAFIKI (nazwy plików w folderze "grafiki")

tlo = wczytaj_obrazek("tlo.png", (135, 206, 235), SZEROKOSC, WYSOKOSC)
obraz_ziemi = wczytaj_obrazek("ziemia.png", (139, 90, 43))
obraz_monety = wczytaj_obrazek("moneta.png", (255, 215, 0))
obraz_kolcow = wczytaj_obrazek("kolce.png", (160, 160, 160))
obraz_mety = wczytaj_obrazek("meta.png", (0, 200, 0))
obraz_podziemia = wczytaj_obrazek("podziemia.png", (169, 90, 43))
obraz_drewno = wczytaj_obrazek("drewno.png", (139, 90, 43))

# --- obrazki zapasowe dla obiektów z animacją ---
obraz_gracza = wczytaj_obrazek("gracz.png", (220, 50, 50), 30, 38)
obraz_wroga = wczytaj_obrazek("wrog.png", (120, 0, 120))
obraz_latajacego = wczytaj_obrazek("latajacy.png", (255, 140, 0))
obraz_pocisku = wczytaj_obrazek("pocisk.png", (255, 60, 60), POCISK_W, POCISK_H)
obraz_znikajacego = wczytaj_obrazek("znikajacy.png", (150, 200, 255))

# --- animacje (ostatni argument to liczba klatek gry na jedną klatkę animacji) ---
animacje_gracza = {
    "stoi": wczytaj_animacje("gracz_stoi", obraz_gracza, 30, 38, 10),
    "idzie": wczytaj_animacje("gracz_idzie", obraz_gracza, 30, 38, 6),
    "skok": wczytaj_animacje("gracz_skok", obraz_gracza, 30, 38, 6),
}
anim_wroga = wczytaj_animacje("wrog", obraz_wroga, ROZMIAR, ROZMIAR, 10)
anim_latajacego = wczytaj_animacje("latajacy", obraz_latajacego, ROZMIAR, ROZMIAR, 8)
anim_pocisku = wczytaj_animacje("pocisk", obraz_pocisku, POCISK_W, POCISK_H, 6)
anim_znikajacy = wczytaj_animacje("znikajacy", obraz_znikajacego, ROZMIAR, ROZMIAR, 8)
anim_znikajacy_ostrz = wczytaj_animacje("znikajacy_ostrz", None, ROZMIAR, ROZMIAR, 5)
anim_mety = wczytaj_animacje("meta", obraz_mety, ROZMIAR, ROZMIAR, 10)



# GŁÓWNA PĘTLA GRY

async def main():
    # ile poziomów jest odblokowanych i najlepszy wynik (0-3 gwiazdki) w każdym z nich
    odblokowane, gwiazdki = wczytaj_postep()

    numer_poziomu = 0
    zycia = LICZBA_ZYC
    punkty = 0
    ostatnie_gwiazdki = 0
    stan = "menu"             # "menu", "gra", "koniec" albo "wynik"

    poziom = wczytaj_poziom(numer_poziomu)
    gracz = stworz_gracza(poziom["start"])
    vy = 0
    na_ziemi = False
    kamera_x = 0
    zwrot = 1                 # 1 = gracz patrzy w prawo, -1 = w lewo
    stan_anim = "stoi"        # którą animację gracza pokazujemy
    tik_gracza = 0            # licznik klatek animacji gracza
    tik = 0                   # ogólny licznik klatek gry (animacje wrogów, bloków, pocisków)

    def start_poziomu(numer):
        """Rozpoczyna wybrany poziom od zera."""
        nonlocal numer_poziomu, zycia, punkty, stan, poziom, gracz, vy, kamera_x
        numer_poziomu = numer
        zycia = LICZBA_ZYC
        punkty = 0
        stan = "gra"
        poziom = wczytaj_poziom(numer)
        gracz = stworz_gracza(poziom["start"])
        vy = 0
        kamera_x = 0

    dziala = True
    while dziala:
        zegar.tick(FPS)
        tik += 1
        mysz = pygame.mouse.get_pos()

        for zdarzenie in pygame.event.get():
            if zdarzenie.type == pygame.QUIT:
                dziala = False

            elif zdarzenie.type == pygame.KEYDOWN:
                klawisz = zdarzenie.key
                if klawisz in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                    if na_ziemi and stan == "gra":
                        vy = SILA_SKOKU
                elif klawisz == pygame.K_ESCAPE and stan != "menu":
                    stan = "menu"
                elif klawisz == pygame.K_RETURN:
                    if stan == "koniec":
                        start_poziomu(numer_poziomu)
                    elif stan == "wynik":
                        if numer_poziomu + 1 < len(POZIOMY):
                            start_poziomu(numer_poziomu + 1)
                        else:
                            stan = "menu"

            elif zdarzenie.type == pygame.MOUSEBUTTONDOWN and zdarzenie.button == 1:
                klik = zdarzenie.pos
                if stan == "menu":
                    for i, prostokat in enumerate(PRZYCISKI_POZIOMOW):
                        if prostokat.collidepoint(klik) and i < odblokowane:
                            start_poziomu(i)
                elif stan in ("koniec", "wynik"):
                    if PRZYCISK_LEWY.collidepoint(klik):
                        stan = "menu"
                    elif PRZYCISK_PRAWY.collidepoint(klik):
                        if stan == "koniec":
                            start_poziomu(numer_poziomu)
                        elif numer_poziomu + 1 < len(POZIOMY):
                            start_poziomu(numer_poziomu + 1)

        # ----- logika gry -----
        if stan == "gra":
            klawisze = pygame.key.get_pressed()
            vx = 0
            if klawisze[pygame.K_LEFT] or klawisze[pygame.K_a]:
                vx = -PREDKOSC
            if klawisze[pygame.K_RIGHT] or klawisze[pygame.K_d]:
                vx = PREDKOSC
            if vx > 0:
                zwrot = 1
            elif vx < 0:
                zwrot = -1

            aktualizuj_znikajace(poziom["znikajace"], gracz)

            vy += GRAWITACJA
            bloki = (poziom["ziemia"] + poziom["drewno"] + poziom["podziemia"]
                     + [b["rect"] for b in poziom["znikajace"] if b["widoczny"]])
            vy, na_ziemi = ruch_i_kolizje(gracz, vx, vy, bloki)

            # nie pozwalamy wyjść poza lewą krawędź poziomu
            if gracz.left < 0:
                gracz.left = 0

            # którą animację gracza pokazać?
            if not na_ziemi:
                nowy_stan_anim = "skok"
            elif vx != 0:
                nowy_stan_anim = "idzie"
            else:
                nowy_stan_anim = "stoi"
            if nowy_stan_anim != stan_anim:
                stan_anim = nowy_stan_anim
                tik_gracza = 0          # nowa animacja zaczyna się od pierwszej klatki
            else:
                tik_gracza += 1

            gracz_zginal = False

            # zbieranie monet
            for moneta in poziom["monety"][:]:
                if gracz.colliderect(moneta):
                    poziom["monety"].remove(moneta)
                    punkty += PUNKTY_MONETA

            # ruch wrogów i zderzenie z nimi
            for wrog in poziom["wrogowie"][:]:
                wrog["rect"].x += 2 * wrog["kierunek"]
                if abs(wrog["rect"].x - wrog["start_x"]) >= DYSTANS_WROGA:
                    wrog["kierunek"] *= -1

                if gracz.colliderect(wrog["rect"]):
                    if vy > 0 and gracz.bottom - wrog["rect"].top < 20:
                        poziom["wrogowie"].remove(wrog)
                        vy = -10          # małe odbicie
                        punkty += PUNKTY_WROG
                    else:
                        gracz_zginal = True

            # latający wrogowie: lecą w lewo i w prawo i co jakiś czas strzelają w dół
            for lat in poziom["latajace"][:]:
                lat["rect"].x += PREDKOSC_LATAJACEGO * lat["kierunek"]
                if abs(lat["rect"].x - lat["start_x"]) >= DYSTANS_LATAJACEGO:
                    lat["kierunek"] *= -1

                lat["licznik"] += 1
                if lat["licznik"] >= CO_ILE_STRZAL:
                    lat["licznik"] = 0
                    # strzela tylko wtedy, gdy jest widoczny na ekranie
                    if -ROZMIAR < lat["rect"].x - kamera_x < SZEROKOSC:
                        pocisk = pygame.Rect(0, 0, POCISK_W, POCISK_H)
                        pocisk.midtop = lat["rect"].midbottom
                        poziom["pociski"].append(pocisk)

                if gracz.colliderect(lat["rect"]):
                    # tak jak ze zwykłym wrogiem - skok na głowę pokonuje latającego
                    if vy > 0 and gracz.bottom - lat["rect"].top < 20:
                        poziom["latajace"].remove(lat)
                        vy = -10
                        punkty += PUNKTY_LATAJACY
                    else:
                        gracz_zginal = True

            # pociski lecą prosto w dół, aż trafią w blok, w gracza albo wylecą poza ekran
            for pocisk in poziom["pociski"][:]:
                pocisk.y += PREDKOSC_POCISKU
                if pocisk.top > WYSOKOSC or pocisk.collidelist(bloki) != -1:
                    poziom["pociski"].remove(pocisk)
                elif gracz.colliderect(pocisk):
                    poziom["pociski"].remove(pocisk)
                    gracz_zginal = True

            # kolce
            for kolec in poziom["kolce"]:
                if gracz.colliderect(kolec):
                    gracz_zginal = True

            # wpadnięcie w dziurę
            if gracz.top > WYSOKOSC + 100:
                gracz_zginal = True

            # śmierć gracza
            if gracz_zginal:
                zycia -= 1
                if zycia <= 0:
                    stan = "koniec"
                else:
                    punkty = 0                               # poziom od nowa, punkty też
                    poziom = wczytaj_poziom(numer_poziomu)
                    gracz = stworz_gracza(poziom["start"])
                    vy = 0

            # dotarcie do mety
            elif poziom["meta"] is not None and gracz.colliderect(poziom["meta"]):
                punkty += BONUS_META
                ostatnie_gwiazdki = oblicz_gwiazdki(punkty, poziom["monet_razem"])
                gwiazdki[numer_poziomu] = max(gwiazdki[numer_poziomu], ostatnie_gwiazdki)
                # odblokowujemy następny poziom (jeśli taki jest)
                odblokowane = max(odblokowane, min(numer_poziomu + 2, len(POZIOMY)))
                zapisz_postep(odblokowane, gwiazdki)
                stan = "wynik"

        # ----- kamera: podąża za graczem w poziomie -----
        kamera_x = gracz.centerx - SZEROKOSC // 2
        kamera_x = max(0, min(kamera_x, poziom["szerokosc"] - SZEROKOSC))

        # ----- rysowanie -----
        if stan == "menu":
            rysuj_menu(odblokowane, gwiazdki, mysz)
        else:
            rysuj_swiat(poziom, gracz, kamera_x, zwrot, stan_anim, tik_gracza, tik)

            # napisy na górze ekranu
            info = f"Poziom: {numer_poziomu + 1}   Życia: {zycia}   Punkty: {punkty}"
            ekran.blit(czcionka.render(info, True, (0, 0, 0)), (10, 10))
            esc = mala_czcionka.render("Esc - menu", True, (0, 0, 0))
            ekran.blit(esc, (SZEROKOSC - esc.get_width() - 10, 12))

            # okienko wyniku po przejściu poziomu
            if stan == "wynik":
                rysuj_panel("POZIOM UKOŃCZONY!", (255, 220, 80))
                napis_na_srodku(f"Wynik: {punkty}", PANEL.y + 85, czcionka)
                for k in range(3):
                    rysuj_gwiazdke((SZEROKOSC // 2 + (k - 1) * 90, PANEL.y + 190),
                                   36, k < ostatnie_gwiazdki)
                ostatni = numer_poziomu + 1 >= len(POZIOMY)
                rysuj_przycisk(PRZYCISK_LEWY, "Menu", mysz)
                rysuj_przycisk(PRZYCISK_PRAWY, "Następny poziom", mysz, aktywny=not ostatni)

            # ekran końca gry (skończyły się życia)
            elif stan == "koniec":
                rysuj_panel("KONIEC GRY", (255, 80, 80))
                napis_na_srodku(f"Twój wynik: {punkty}", PANEL.y + 100, czcionka)
                napis_na_srodku("Spróbuj jeszcze raz!", PANEL.y + 160, czcionka)
                rysuj_przycisk(PRZYCISK_LEWY, "Menu", mysz)
                rysuj_przycisk(PRZYCISK_PRAWY, "Jeszcze raz", mysz)

        pygame.display.flip()
        await asyncio.sleep(0)   # WAŻNE: bez tego przeglądarka się zawiesi

    pygame.quit()


asyncio.run(main())