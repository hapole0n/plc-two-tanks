English | [Polski](README.pl.md)

# plc-two-tanks

![The ladder network of 2025: the current runs through a contact of the wrong tank, the pump does not stop and tank 2 overflows](docs/assets/banner.webp)

[![CI](https://github.com/hapole0n/plc-two-tanks/actions/workflows/ci.yml/badge.svg)](https://github.com/hapole0n/plc-two-tanks/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-000080)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.11%2B-008080)

In March 2025 the three of us wrote a ladder program for a Siemens S7-1200 that fills two tanks with two pumps. The report shows the network of pump 2, and here it is copied from that screenshot. The network of pump 1 is on no picture, so it is assumed: the same drawing with the tanks exchanged.

In class the inputs were buttons and the outputs were lamps. The lamps lit up as we expected, and the report says that the program works. The simulation with two tanks was meant to show what happens when a level sensor lies, but no sensor has to lie. When tank 1 loses more water than tank 2, **tank 2 overflows after 111 seconds with all sensors working**, and after 134 if the missing network had no mistake. The pump of tank 2 looks at the full mark of tank 1.

This repository has a simulator for ladder diagrams written as plain text, the programs of 2025, a new program, and a search through all states: the new one never overflows, whatever a single sensor says.

## A sensor sticks

![The sensor Pelny1 is stuck at 0: on the left the program of 2025 floods tank 2, on the right the new program stops with an alarm](docs/assets/stuck.webp)

The same tanks, the same fault: the sensor "tank 1 is full" always says no, and nobody takes water. On the left (pump 1 with the assumed network) the pump of tank 2 waits for that sensor and floods its tank after 100 seconds. On the right the new program stops pump 1 after 45 seconds above the half mark, at 95 %, and switches the alarm on. Tank 2 is not affected. Green wires carry current.

The names stayed Polish, as in 2025: Polowa is half, Pelny is full, Zbiornik is tank and here also its pump. In the new program Nalewanie is filling, Zrodlo is the source of the water, Kasuj clears the alarms and Sprawdz asks somebody to look at the half sensor.

## All 16 combinations

Four sensors give 16 combinations. This is pump 2 in the program of 2025:

| Tank 1 | Tank 2 below half | between half and full | full | full without half, impossible |
|---|---|---|---|---|
| below half | runs | runs | **runs, overflow** | **runs, overflow** |
| between | runs | runs | **runs, overflow** | stops |
| full | runs | stops | stops | stops |
| full without half, impossible | runs | stops | stops | **runs, overflow** |
| **New program, always** | runs | goes on until full | stops | stops, alarm |

In 4 of the 8 combinations in which tank 2 reports "full", its pump runs. Two of the four can happen with working sensors.

The old program is right in the other 12. It always fills a tank that is below half. When both tanks lose water equally fast, they are full in the same moment and both pumps stop (pump 1 with the assumed network). With no button pressed the lamp of pump 2 is on, with all four pressed it is off, as it should be. Among the combinations that working sensors can give, the mistake shows only when Polowa2 and Pelny2 are pressed and Pelny1 is not. The report does not say which combinations we tried.

## The mistake

![The screen of 17 March 2025, network 2](docs/screens/network2_2025-03-17.png)

The first and the third rung end with Pelny1. The report says that the pumps fill the two tanks independently, so for the pump of tank 2 it should be Pelny2. With these two contacts changed ([two_tanks_two_contacts.lad](programs/two_tanks_two_contacts.lad)) the program is right for every combination that working sensors can give.

The report shows only this network. The file with both tanks says that its network 1 is an assumption ([two_tanks_2025_mirrored.lad](programs/two_tanks_2025_mirrored.lad)). The table of the 16 combinations does not depend on it, and the overflow does not either. Next to a network 1 without a mistake, tank 2 overflows after 134 s instead of 111. The search described below needs no network 1 at all: it lets tank 1 be full or empty in any second and finds the overflow with network 2 alone.

## Half an hour with every fault

![17 situations and three programs: which tank overflows, which stays empty, when a lamp reports it](docs/assets/faults.png)

Every run starts with two empty tanks. The two changed contacts repair normal work, but a full sensor that is stuck at 0 still floods the tank.

The new program has a disadvantage. When it does not trust its sensors, it stops, and the tank runs empty until somebody comes. With a stuck half sensor the old program keeps water in both tanks and the new one does not. If the half sensor is stuck at 1, the pump does not start at all, and a lamp asks somebody to look at the sensor after 330 s. When the sensor sticks in a full tank, the level at that moment is still 47 % with an outflow of 0.10 % in a second and 30.5 % with 0.15. With 0.25, the largest outflow, the tank is already empty.

![Levels over time for both programs, with working sensors and with a stuck one](docs/assets/levels.png)

## The new program

![Networks 2 to 5 at work: fill, stop at full, wait for half, fill again, and stop when the source is empty](docs/assets/cycle.webp)

[two_tanks_2026.lad](programs/two_tanks_2026.lad) keeps the addresses of the four sensors and the two pumps. It adds a sensor in the source, a button and three lamps.

- A pump starts only below the half mark. Whatever stops it, it does not start again above that mark. In half an hour in which both tanks lose water equally fast, the two pumps together start 16 times, in the program of 2025 (network 1 assumed) 5118 times, because there the level sits at a mark and the sensor switches all the time. Half of the 5118 starts belong to pump 2, the network from the report.
- Filling has two time limits: 80 s to reach half and 45 s from half to full. A pump that does not start, a dry pump and a level sensor stuck at 0 all end in one of them.
- "Full" without "half" for one second is an alarm.
- No water in the source stops both pumps in the same scan.
- The alarm survives a power cut. Only the button clears it.
- A tank that is between the marks for 330 s and is not being filled switches the third lamp on, because its half sensor may be stuck at 1. The lamp stops no pump. The slowest use of water in these runs takes 300 s from full to half. With slower use the lamp comes on although nothing is broken.

The 45 seconds are calculated. The slowest normal filling from half to full takes 40 s, and from half to the brim the pump needs at least 50 s.

### The search through all states

`laddersim prove` starts with an empty tank and tries everything: in every second the outflow is zero or the largest one, the button is pressed or not, the other tank is full or empty, and one chosen sensor says yes or no as it likes. It visits every state that the controller and one tank can reach.

| Program | Sensor that lies | States | Highest level |
|---|---|---:|---:|
| 2025 | none | stops at the first overflow | over the brim after 101 s |
| two contacts changed | none | 651 | 80.75 % |
| two contacts changed | Polowa2 | stops at the first overflow | over the brim after 101 s |
| two contacts changed | Pelny2 | stops at the first overflow | over the brim after 101 s |
| 2026 | none | 2727 | 80.75 % |
| 2026 | Polowa2 | 29340 | 80.75 % |
| 2026 | Pelny2 | 29290 | 95.75 % |
| 2026 | Zrodlo | 28110 | 80.75 % |

One tank is enough, because the networks of the two tanks are the same and share only the source and the button. The third lamp is left out, because no other network reads it. Tests check both.

## How it works

```mermaid
flowchart LR
    T[.lad file] --> P[parser: wires and elements]
    P --> S[scan: read inputs, run networks, write outputs]
    S -->|pumps| W[two tanks]
    W -->|true levels| L[sensors, one may lie]
    L --> S
    P --> E[export: structured text]
    E --> I[interpreter]
    I -->|same outputs?| S
```

A program is a drawing in a text file:

```text
NETWORK 4: tank 1: end of filling
|--[ Pelny1 ]--+--(R Nalewanie1 )--|
|--[/Zrodlo ]--+
|--[ Alarm1 ]--+
```

The parser finds the wires, numbers them and puts the elements into an order in which every contact comes after everything that feeds it. Contacts, negated contacts, coils, set and reset, TON, TOF and CTU are supported. Current runs only from left to right, as in the S7-1200, so a branch cannot feed another rung backwards.

One scan copies the inputs, runs the networks from the first to the last and hands over the outputs. A coil is visible to the networks below it in the same scan and to those above it in the next one. The tests check both.

The same programs in structured text are in [st/exported](st/exported). The new program is also written a second time as normal structured text with IF ([st/two_tanks_2026.st](st/two_tanks_2026.st)). A small interpreter runs these files next to the ladder version on random inputs, with scans from 20 ms to 5 s and power cuts, and compares every output of every scan.

## What went wrong and what I changed

| Where | Mistake | Now |
|---|---|---|
| two tanks, 2025 | two contacts with the address of the other tank, overflow with working sensors | found by the table of all combinations, `tests/test_programs.py` keeps it |
| two tanks, 2025 | tried with buttons, without water and without a list of combinations | 16 combinations, 17 situations, all states |
| motor, 2025 | the report says that both contacts must be closed, on the picture they are parallel, so one is enough | [motor_2025.lad](programs/motor_2025.lad) and a test |
| motor with set and reset, 2025 | the report says that "start" sets the output, on the [picture](docs/screens/motor_set_reset_2025-03-03.png) it resets it: the button start stops the motor | [motor_set_reset_2025.lad](programs/motor_set_reset_2025.lad) and a test |
| this repository | the first version of the new program said nothing when a half sensor was stuck at 1 and the tank ran empty | a lamp after 330 s, a test checks that it comes on in these two of the 17 situations and in no other |
| this repository | the search cut the level at the brim before it compared it and missed the overflow of 2025 | the brim is checked first, a test expects the overflow after 101 s |

## Run it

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

`show` prints the network with the given inputs at 1. The sign `=` is a wire with current:

```text
|==[ Polowa2 ]==[ Polowa1 ]==[/Pelny1 ]==+==( Zbiornik2 )==|
|==[/Polowa2 ]--[ Polowa1 ]--[/Pelny2 ]==+
|==[/Polowa1 ]--[ Polowa2 ]--[/Pelny1 ]==+
|==[/Polowa1 ]--[/Polowa2 ]==============+
```

`laddersim results` writes all numbers of this page to [results.json](results.json). The pictures need `pip install -e ".[pictures]"` and `python tools/films.py`, `python tools/charts.py`. The films in full quality are in the [release](https://github.com/hapole0n/plc-two-tanks/releases/latest).

## Structure

```text
programs/       ladder programs: 2025 from the pictures, 2026, with comments
st/             the same programs as structured text
src/laddersim/  ladder (parser), plc (scan), st, plant (tanks), check (faults, search), command line
tests/          91 tests
docs/screens/   two pictures of the screen from 2025, cut to the networks
coursework/     three pictures from the two reports, unchanged
tools/          films and charts
```

## Limits

- The new program ran only in this simulator, on no controller and not in TIA Portal. The structured text is written after IEC 61131-3 with addresses in the declarations. TIA Portal wants its tags in a table, so it cannot take the files as they are.
- The tanks are a model with chosen numbers: a pump gives 1 % of the height in a second, at most 0.25 % flows out, the marks are at 50 and 80 %. Another tank needs other times.
- The sensors in the model switch at exactly one level. A real float switches off a little lower, so the old program would start its pumps less often than here.
- One sensor may lie, not two. No program helps when the contactor of a pump does not open: then the tank overflows, see the last line of the picture. That needs a second contactor or an overflow pipe.
- Counters and TOF are tested, but none of the programs uses them.

Ideas for later: a page where the sensors can be broken in the browser, a third sensor that finds the stuck half mark, normally closed full sensors, so that a broken wire means "full".

## About

Laboratory of the course Podstawy automatyzacji (basics of automation), Lublin University of Technology, 3 and 17 March 2025. Team: Oleh Kropyva, Illia Lipsha, Krzysztof Lisek. The simulator and the new program are from December 2026.

The files in `coursework/` were put into git in December 2026, each commit carries the date of the report from which its picture comes. Everything else carries the day on which it was written, also the programs of 2025, which are copied from the pictures. The two reports are not here, because they show the network and the folders of the laboratory.

S7-1200 and TIA Portal are names of Siemens products. This project has no connection with Siemens. The code is under the [MIT licence](LICENSE), the fonts in `tools/style/fonts` are under the SIL Open Font License.

Contact: mail@kropyva.com
