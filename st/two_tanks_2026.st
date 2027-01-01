(* Two tanks, the program of December 2026 in structured text.
   Written separately from the ladder version with the same inputs, outputs and times.
   tests/test_st.py runs both side by side on random sensors and compares every output of every scan. *)
PROGRAM two_tanks_2026
VAR
    Polowa1    AT %I1.0 : BOOL;  (* half mark of tank 1 *)
    Pelny1     AT %I1.1 : BOOL;  (* full mark of tank 1 *)
    Polowa2    AT %I1.2 : BOOL;
    Pelny2     AT %I1.3 : BOOL;
    Zrodlo     AT %I1.4 : BOOL;  (* there is water in the source *)
    Kasuj      AT %I1.5 : BOOL;  (* button: clear the alarms *)
    Zbiornik1  AT %Q0.0 : BOOL;  (* pump of tank 1 *)
    Zbiornik2  AT %Q0.1 : BOOL;
    Awaria     AT %Q0.2 : BOOL;  (* lamp: alarm *)
    BrakWody   AT %Q0.3 : BOOL;  (* lamp: the source is empty *)
    Sprawdz    AT %Q0.4 : BOOL;  (* lamp: no filling for a long time, look at the half sensor *)
    Nalewanie1 AT %M0.0 : BOOL;  (* tank 1 is being filled *)
    Nalewanie2 AT %M0.1 : BOOL;
END_VAR
VAR RETAIN
    Alarm1     AT %M1.0 : BOOL;
    Alarm2     AT %M1.1 : BOOL;
END_VAR
VAR
    T_dol1 : TON;  T_gora1 : TON;  T_czujniki1 : TON;  T_czeka1 : TON;
    T_dol2 : TON;  T_gora2 : TON;  T_czujniki2 : TON;  T_czeka2 : TON;
END_VAR

IF Kasuj THEN
    Alarm1 := FALSE;
    Alarm2 := FALSE;
END_IF;

(* tank 1 *)
IF NOT (Polowa1 OR Pelny1 OR Alarm1) AND Zrodlo THEN
    Nalewanie1 := TRUE;
END_IF;
T_dol1(IN := Nalewanie1 AND NOT Polowa1, PT := T#80s);
T_gora1(IN := Nalewanie1 AND Polowa1, PT := T#45s);
T_czujniki1(IN := Pelny1 AND NOT Polowa1, PT := T#1s);
Alarm1 := Alarm1 OR T_dol1.Q OR T_gora1.Q OR T_czujniki1.Q;
IF Pelny1 OR Alarm1 OR NOT Zrodlo THEN
    Nalewanie1 := FALSE;
END_IF;
Zbiornik1 := Nalewanie1;

(* tank 2 *)
IF NOT (Polowa2 OR Pelny2 OR Alarm2) AND Zrodlo THEN
    Nalewanie2 := TRUE;
END_IF;
T_dol2(IN := Nalewanie2 AND NOT Polowa2, PT := T#80s);
T_gora2(IN := Nalewanie2 AND Polowa2, PT := T#45s);
T_czujniki2(IN := Pelny2 AND NOT Polowa2, PT := T#1s);
Alarm2 := Alarm2 OR T_dol2.Q OR T_gora2.Q OR T_czujniki2.Q;
IF Pelny2 OR Alarm2 OR NOT Zrodlo THEN
    Nalewanie2 := FALSE;
END_IF;
Zbiornik2 := Nalewanie2;

Awaria := Alarm1 OR Alarm2;
BrakWody := NOT Zrodlo;

(* between the marks for longer than the slowest normal use of the water *)
T_czeka1(IN := Polowa1 AND NOT (Pelny1 OR Nalewanie1), PT := T#330s);
T_czeka2(IN := Polowa2 AND NOT (Pelny2 OR Nalewanie2), PT := T#330s);
Sprawdz := T_czeka1.Q OR T_czeka2.Q;

END_PROGRAM
